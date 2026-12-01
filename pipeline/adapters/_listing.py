"""Обход публичных листингов; фильтрация состояния выполняется после проверки карточек."""
import re
from urllib.parse import urljoin, urlsplit

from ..models import Offer
from ..normalize import detect_color, detect_qty, edition_text, split_title
from . import _html


def walk(http, first, parse, sections, **request_options):
    url = first
    visited, seen, offers = set(), set(), {}
    while url:
        if url in visited or urlsplit(url).netloc != urlsplit(first).netloc:
            raise ValueError(f"Некорректная пагинация {url}")
        visited.add(url)
        doc = _html.soup(http.get(url, **request_options).content)
        ids, batch, following = parse(doc, url)
        if not set(ids) - seen:
            raise ValueError(f"Пустая или повторная страница {url}")
        seen.update(ids)
        offers.update((o.external_id, o) for o in batch)
        url = urljoin(url, following) if following else None
    if sections is not None:
        sections[first] = f"Страниц: {len(visited)}"
    return list(offers.values())


def href(doc, selector):
    link = doc.select_one(selector)
    return link["href"] if link else None


def offer(base, key, link, title, price, stock, img=None, artist=None, album=None):
    if not key or not link or not title:
        raise ValueError("У позиции отсутствует идентификатор, ссылка или название")
    guessed_artist, guessed_album = split_title(title)
    album = album or guessed_album
    if album:
        album = re.sub(r"\s+\d*LP$", "", album, flags=re.I)
    edition = edition_text(title)
    return Offer(str(key), urljoin(base, link), title, price, stock,
                 artist_hint=artist or guessed_artist, album_hint=album,
                 color=detect_color(edition), color_raw=edition, format_qty=detect_qty(edition or title),
                 image_url=_html.image_src(img, base))
