"""Видика (vidika.su) — Webasyst Shop-Script. Берём только категории с пластинками в наличии.

Большая часть каталога (~60 тыс.) — «под заказ» со сроком 2–3 месяца, её не показываем.
В карточке: «Виниловая пластинка Артист - Альбом (2LP) Grey», исполнитель, «В наличии», цена и старая цена.
"""

import re
from urllib.parse import parse_qs, urlsplit

from ..http import PoliteSession
from ..models import Offer, Shop
from ..normalize import detect_color, detect_qty, edition_text, split_title
from . import _html

SHOP = Shop(code="vidika", name="Видика", base_url="https://vidika.su", adapter="webasyst_html")
CATEGORIES = ["/category/zarubezhnyy-vinil/", "/category/russkiy-vinil/"]
TITLE_PREFIX = re.compile(r"^виниловая пластинка\s+", re.I)
# «США Eminem - Stans»: страна издания перед исполнителем
COUNTRY_PREFIX = re.compile(r"^(США|UK|EU|Европа|Япония|Japan|Германия|Germany)\s+", re.I)


def fetch(http: PoliteSession, *, sections: dict | None = None) -> list[Offer]:
    offers: dict[str, Offer] = {}
    for category in CATEGORIES:
        seen_in_category: set[str] = set()
        last_page = 1
        for page in range(1, 500):
            html = http.get(SHOP.base_url + category, params={"page": page}).text
            doc = _html.soup(html)
            batch = _parse_cards(doc)
            if not batch:
                if page == 1 and not doc.select_one("div.products__item") and "Не найдено ни одного товара." in html:
                    reason = "пустой раздел"
                    break
                raise ValueError(f"Не распознаны карточки на странице {page} раздела {category}")
            fresh = {offer.external_id: offer for offer in batch if offer.external_id not in seen_in_category}
            if not fresh:
                raise ValueError(f"Повтор карточек на странице {page} раздела {category}")
            seen_in_category.update(fresh)
            offers.update(fresh)

            for link in doc.select("ul.pagin a[href]"):
                href = urlsplit(link["href"])
                numbers = parse_qs(href.query).get("page", [])
                if href.path in ("", category) and numbers and numbers[0].isdigit():
                    last_page = max(last_page, int(numbers[0]))
            if page == last_page:
                reason = f"последняя страница ({page})"
                break
        else:
            raise ValueError(f"Достигнут предел страниц раздела {category}")
        if sections is not None:
            sections[category] = reason

    return list(offers.values())


def parse_listing(html: str) -> list[Offer]:
    return _parse_cards(_html.soup(html))


def _parse_cards(doc) -> list[Offer]:
    offers = []
    for card in doc.select("div.products__item"):
        link = card.select_one("a[href]")
        pid = card.select_one("[data-product-id]")
        img = card.select_one("img[alt]")
        if not link or not pid or not img:
            continue
        title = COUNTRY_PREFIX.sub("", TITLE_PREFIX.sub("", img["alt"]).strip())
        card_text = _html.text(card)
        match = re.search(r"Исполнитель:\s*(.+?)\s+(?:В наличии|Под заказ|Нет в наличии|Предзаказ|Артикул)", card_text)
        artist_hint = match.group(1).strip() if match else None
        artist, album = split_title(title)
        edition = edition_text(title)
        offers.append(Offer(
            external_id=pid["data-product-id"],
            url=_html.absolute(SHOP.base_url, link["href"]),
            raw_title=title,
            price=_html.price(_html.text(card.select_one(".products__pr-price-new .price, .products__pr-price .price"))),
            in_stock="В наличии" in card_text and not re.search(r"Под заказ|Нет в наличии|Предзаказ", card_text),
            artist_hint=artist_hint or artist,
            album_hint=album,
            color=detect_color(edition),
            color_raw=edition,
            format_qty=detect_qty(edition),
            image_url=_html.image_src(img, SHOP.base_url),
        ))
    return offers
