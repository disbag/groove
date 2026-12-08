"""Выгрузка статических JSON для сайта: каталог постранично, карточки, поиск, метаданные."""

import hashlib
import json
import re
import shutil
from datetime import datetime, timezone
from pathlib import Path

from .normalize import fold, title_key
from .russian_music import GENRE as RUSSIAN_MUSIC, includes_russian_artist
from .textmatch import is_compilation

# Магазины указывают David Bowie; в подписи Discogs также перечислены композиторы и оркестр.
CATALOG_ARTIST_BY_MASTER = {50707: "David Bowie"}

# Кредиты проверены по Discogs. Используем их для уже сохранённых альбомов до обновления метаданных.
LEGACY_ARTIST_NAMES = {
    4334469: ["Anderson .Paak", "Various"],
    173584: ["Avey Tare", "Panda Bear"],
    1830618: ["Andreas Vollenweider"],
}

# «БГ» и «БГ+» имеют один ключ после нормализации.
ARTIST_ALIASES = {title_key("БГ"): "Борис Гребенщиков"}

PAGE_SIZE = 48
SORTS = {
    "new": lambda c: (-c["first_seen_at"].timestamp(), c["id"]),
    "price": lambda c: (c["min_price"], c["artist_display"].lower()),
    "az": lambda c: (c["artist_display"].lower(), c["title"].lower()),
}
# Жанры Discogs → адрес страницы и русское название (порядок = порядок на сайте)
GENRES = [
    ("russian-music", RUSSIAN_MUSIC, "Русская музыка"),
    ("rock", "Rock", "Рок"),
    ("electronic", "Electronic", "Электроника"),
    ("pop", "Pop", "Поп"),
    ("hip-hop", "Hip Hop", "Хип-хоп"),
    ("jazz", "Jazz", "Джаз"),
    ("funk-soul", "Funk / Soul", "Фанк и соул"),
    ("stage-screen", "Stage & Screen", "Саундтреки"),
    ("classical", "Classical", "Классика"),
    ("folk-world-country", "Folk, World, & Country", "Фолк и кантри"),
    ("reggae", "Reggae", "Регги"),
    ("blues", "Blues", "Блюз"),
    ("latin", "Latin", "Латино"),
    ("childrens", "Children's", "Детская"),
]
GENRE_SLUG = {name: slug for slug, name, _ in GENRES}
HIDDEN_GENRES = {"Non-Music", "Brass & Military"}


def run(conn, out_dir: Path) -> dict:
    cards = conn.execute("select * from catalog_card").fetchall()
    for card in cards:
        card["artist_display"] = CATALOG_ARTIST_BY_MASTER.get(card["id"]) or collapse_repeated_artist(card["artist_display"])
    offers = conn.execute(
        """select o.master_id, o.price, o.url, o.color, o.color_raw, o.format_qty, o.image_url,
                  s.code as shop, s.name as shop_name,
                  r.year as r_year, r.country, r.label, r.catno, r.format_desc
           from live_offer o
           join shop s on s.id = o.shop_id
           left join release r on r.id = o.release_id
           where o.master_id is not null
           order by o.price"""
    ).fetchall()
    masters = {
        row["id"]: row
        for row in conn.execute(
            "select id, tracklist, artist_names from master where id = any(%s)", ([c["id"] for c in cards],)
        )
    }
    shops = conn.execute(
        """select s.code, s.name, s.base_url, count(*) as offers
           from shop s join live_offer o on o.shop_id = s.id
           where o.master_id is not null
           group by s.id order by s.name"""
    ).fetchall()

    by_master: dict[int, list[dict]] = {}
    for offer in offers:
        by_master.setdefault(offer["master_id"], []).append(offer)

    if out_dir.exists():
        shutil.rmtree(out_dir)
    (out_dir / "card").mkdir(parents=True)

    # Обложка: Discogs, а если её нет — фото из самого дешёвого предложения магазина.
    # shop_image нужен и сайту: i.discogs.com работает через Cloudflare, который в РФ бывает недоступен.
    for card in cards:
        fallback = next((o["image_url"] for o in by_master.get(card["id"], []) if o["image_url"]), None)
        card["thumb"] = card["cover_thumb"] or fallback
        card["cover"] = card["cover_url"] or fallback
        card["shop_image"] = fallback if fallback != card["cover"] else None

    for card in cards:
        card["artist_names"] = masters[card["id"]]["artist_names"]
        if includes_russian_artist(card["artist_display"], card["artist_names"]):
            card["genres"] = list(dict.fromkeys([*(card["genres"] or []), RUSSIAN_MUSIC]))
    artists = _artists(cards)
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    for card in cards:
        _write(out_dir / "card" / f"{card['id']}.json", _card_json(card, by_master.get(card["id"], []),
                                                                  masters.get(card["id"]), now))

    groups = {"all": cards}
    for card in cards:
        for genre in card["genres"] or []:
            if genre in GENRE_SLUG:
                groups.setdefault(GENRE_SLUG[genre], []).append(card)
    pages = 0
    for slug, items in groups.items():
        for sort, key in SORTS.items():
            ordered = sorted(items, key=key)
            total_pages = max(1, -(-len(ordered) // PAGE_SIZE))
            for page in range(total_pages):
                chunk = ordered[page * PAGE_SIZE:(page + 1) * PAGE_SIZE]
                _write(out_dir / "catalog" / slug / sort / f"{page + 1}.json", {
                    "page": page + 1, "pages": total_pages, "total": len(ordered),
                    "items": [_list_item(c) for c in chunk],
                })
                pages += 1

    for artist in artists:
        _write(out_dir / "artist" / f"{artist['slug']}.json", {
            "slug": artist["slug"], "name": artist["name"],
            "albums": [_list_item(c) for c in sorted(artist["cards"], key=lambda c: (c["year"] or 9999, c["title"].lower()))],
        })
    _write(out_dir / "artists.json", [
        [a["slug"], a["name"], len(a["cards"]), a["min_price"], artist_letter(a["name"])] for a in artists
    ])

    _write(out_dir / "search.json", [
        [c["id"], f"{c['artist_display']} — {c['title']}", c["year"], c["min_price"]]
        for c in sorted(cards, key=SORTS["az"])
    ])
    meta = {
        "generated_at": now,
        "albums": len(cards),
        "offers": len(offers),
        "shops": [{"code": s["code"], "name": s["name"], "url": s["base_url"], "offers": s["offers"]} for s in shops],
        "genres": [
            {"slug": slug, "name": name, "ru": ru, "count": len(groups.get(slug, []))}
            for slug, name, ru in GENRES if groups.get(slug)
        ],
        "artists": len(artists),
        "page_size": PAGE_SIZE,
    }
    _write(out_dir / "meta.json", meta)
    return {"albums": len(cards), "offers": len(offers), "catalog_pages": pages, "artists": len(artists)}


_ARTIST_PARTS = re.compile(r"\s+(?:=|/|&|\+|-)\s+|\s*,\s+|\s+/|/\s+")


def collapse_repeated_artist(name: str) -> str:
    """Подпись Discogs из одного и того же имени через разделитель — один исполнитель:
    «Koto / Koto» → «Koto», «Tatsuro Yamashita = Tatsuro Yamashita» → «Tatsuro Yamashita».
    Повтор без разделителя — настоящее имя: «Duran Duran», «Talk Talk», «Манго-Манго»."""
    parts = [p for p in _ARTIST_PARTS.split(name or "") if p.strip()]
    if len(parts) > 1 and len({title_key(p) for p in parts}) == 1:
        return parts[0].strip()
    return name


def artist_slug(name: str) -> str:
    """Адрес страницы исполнителя: «Björk» → bjork, «AC/DC» → ac-dc, «Кино» → кино.

    Длинные подписи (классика с оркестром и дирижёром) укорачиваем и добавляем хеш: имя файла
    на Pages не должно быть длиннее 255 байт, а кириллица занимает по два байта на букву."""
    slug = re.sub(r"[\W_]+", "-", fold(name)).strip("-")
    if len(slug.encode()) > 120:
        slug = slug[:50].rstrip("-") + "-" + hashlib.sha1(title_key(name).encode()).hexdigest()[:8]
    return slug


def _sort_name(name: str) -> str:
    """Имя для сортировки: без «The» и знаков в начале — «'Baby Face' Willette» → baby face willette."""
    return re.sub(r"^[\W_]+", "", fold(name)).removeprefix("the ").lstrip()


def artist_letter(name: str) -> str:
    """Буква в алфавитном указателе: «The Beatles» → B, «Björk» → B, «Кино» → К, «*NSYNC» → N, «2Pac» → #."""
    match = re.search(r"[^\W_]", re.sub(r"^\W*the\s+", "", name, flags=re.I))
    if not match or not match.group().isalpha():
        return "#"
    first = match.group()
    folded = fold(first)[:1]
    # латиницу с диакритикой — к основной букве; остальные алфавиты (кириллица, хангыль) — как есть
    return (folded if folded.isascii() and folded.isalpha() else first).upper().replace("Ё", "Е")


def _artists(cards: list[dict]) -> list[dict]:
    """Добавляет альбом на страницу каждого основного исполнителя."""
    groups: dict[str, dict] = {}
    credits: list[tuple[dict, list[str]]] = []
    for card in cards:
        override = CATALOG_ARTIST_BY_MASTER.get(card["id"])
        names = [override] if override else card.get("artist_names") or LEGACY_ARTIST_NAMES.get(card["id"])
        if not names:
            primary, *_ = re.split(r"\s+(?:featuring|feat\.|ft\.)\s+", card["artist_display"], maxsplit=1, flags=re.I)
            names = [primary]
        keys = []
        for name in names:
            if name.casefold() in {"various", "various artists"}:
                name = "Various"
            elif is_compilation(name):
                continue
            key = title_key(name.split(" = ", 1)[0])
            if canonical := ARTIST_ALIASES.get(key):
                name = canonical
                key = title_key(canonical)
            if not key or key in keys:
                continue
            keys.append(key)
            group = groups.setdefault(key, {"names": {}, "cards": []})
            group["names"][name] = group["names"].get(name, 0) + 1
            group["cards"].append(card)
        credits.append((card, keys))

    artists = []
    links = {}
    for key, group in groups.items():
        name = max(group["names"], key=lambda n: (group["names"][n], -len(n), n))
        slug = artist_slug(name)
        links[key] = {"slug": slug, "name": name}
        artists.append({"slug": slug, "name": name, "cards": group["cards"],
                        "min_price": min(c["min_price"] for c in group["cards"])})
    for card, keys in credits:
        card["artist_links"] = [links[key] for key in keys]
        card["artist_slug"] = links[keys[0]]["slug"] if keys else None
    # цифры и знаки — в начало, под «#»
    return sorted(artists, key=lambda a: (artist_letter(a["name"]) != "#", _sort_name(a["name"]), a["slug"]))


def _list_item(card: dict) -> dict:
    return {
        "id": card["id"], "a": card["artist_display"], "t": card["title"], "y": card["year"],
        "c": card["thumb"], "cv": card["cover"], "s": card["shop_image"], "p": card["min_price"],
        "n": card["shops_in_stock"], "col": card["has_coloured"],
    }


def _card_json(card: dict, offers: list[dict], master: dict | None, now: str) -> dict:
    return {
        "id": card["id"],
        "artist": card["artist_display"],
        "artist_slug": card["artist_slug"],
        "artist_links": card["artist_links"],
        "title": card["title"],
        "year": card["year"],
        "genres": [genre for genre in card["genres"] or [] if genre not in HIDDEN_GENRES],
        "styles": card["styles"],
        "cover": card["cover"],
        "thumb": card["thumb"],
        "shop_image": card["shop_image"],
        "discogs": card["discogs_uri"],
        "min_price": card["min_price"],
        "tracklist": (master or {}).get("tracklist") or [],
        "offers": [
            {
                "shop": o["shop"], "shop_name": o["shop_name"], "price": o["price"], "url": o["url"],
                "color": o["color"], "color_raw": o["color_raw"], "lp": o["format_qty"],
                "year": o["r_year"], "country": o["country"], "label": o["label"], "catno": o["catno"],
            }
            for o in offers
        ],
        "updated": now,
    }


def _write(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
