"""Прайсы новых запечатанных пластинок. Заказ по строке прайса со страницы каталога."""
import hashlib
import re
from urllib.parse import urljoin

import xlrd

from ..models import Shop
from ..normalize import clean_barcode, detect_color, detect_qty, to_price
from . import _html, _listing

SHOP = Shop("vinyloman", "Vinyloman", "https://www.vinyloman.ru", "xls")
LISTING = SHOP.base_url + "/katalog"


def cell(value):
    return str(int(value)) if isinstance(value, float) and value.is_integer() else str(value).strip()


def parse_sheet(content, kind, url):
    sheet = xlrd.open_workbook(file_contents=content).sheet_by_index(0)
    offers = []
    for row in sheet.get_rows():
        fields = [cell(c.value) for c in row]
        artist, album, code = fields[:3]
        price = to_price(fields[3 if kind == "prochie" else 4])
        if not artist or not album or not price:
            continue
        if kind == "prochie":
            stock = True  # прайс раздела «Наличие», без колонки количества
            edition = fields[5]
        else:
            quantity = re.search(r"\d+", fields[5])
            stock = bool(quantity and int(quantity.group()) > 0)
            edition = fields[-1]
        barcode = clean_barcode(code) if code.isdigit() else None
        identity = code or hashlib.sha256(f"{artist}|{album}|{edition}".encode()).hexdigest()[:24]
        o = _listing.offer(LISTING, f"{kind}:{identity}", url, f"{artist} – {album}", price, stock,
                           artist=artist, album=album)
        o.barcode = barcode
        o.color_raw = edition or None
        o.color = detect_color(edition)
        o.format_qty = detect_qty(album)
        offers.append(o)
    if not offers:
        raise ValueError(f"Пустой прайс Vinyloman: {kind}")
    return offers


def fetch(http, *, sections=None):
    doc = _html.soup(http.get(LISTING).content)
    offers = []
    for kind in ("firma", "russia", "prochie"):
        link = doc.find("a", href=re.compile(rf"/images/katalog/{kind}[^/]*\.xls$", re.I))
        if not link:
            raise ValueError(f"Отсутствует прайс Vinyloman: {kind}")
        article = link.find_parent("article")
        landing = article.select_one("h2 a[href]") if article else None
        offers.extend(parse_sheet(http.get(urljoin(LISTING, link["href"])).content, kind,
                                  urljoin(LISTING, landing["href"]) if landing else LISTING))
        if sections is not None:
            sections[kind] = "прайс прочитан"
    return offers
