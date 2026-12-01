import re
from urllib.parse import urljoin

from ..models import Shop
from . import _html, _listing

SHOP = Shop("vinylmarkt", "Vinylmarkt", "https://vinylmarkt.ru", "bitrix_html")
LISTING = SHOP.base_url + "/catalog/vinilovye_plastinki/?NEXT_SMART_FILTER_299=1696975952&set_filter=y"


def parse(doc, url):
    rows = doc.select(".catalog_item[id]")
    offers = []
    for c in rows:
        title = _html.text(c.select_one(".item-title"))
        if not title.startswith("Виниловая пластинка "):
            continue
        title = title.removeprefix("Виниловая пластинка ")
        artist, sep, album = title.partition(" / ")
        price = c.select_one('.price[data-currency=RUB][data-value]')
        stock = _html.text(c.select_one(".item-stock .value")).casefold()
        offers.append(_listing.offer(url, c["id"].rsplit("_", 1)[-1], _listing.href(c, ".item-title a"), title,
                      _html.price(price["data-value"]) if price else None, stock in {"много","достаточно","мало","в наличии"},
                      c.select_one("img"), artist if sep else None,
                      re.split(r"\s+\(", album)[0] if sep else None))
    following = _listing.href(doc, 'a.flex-next[href*="PAGEN_1="]')
    return [c["id"] for c in rows], offers, urljoin(url, following) if following else None


def fetch(http, *, sections=None):
    return _listing.walk(http, LISTING, parse, sections, params={"ajax_get": "Y"},
                         headers={"X-Requested-With": "XMLHttpRequest"})
