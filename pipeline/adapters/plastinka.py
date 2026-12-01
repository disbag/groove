import re
from urllib.parse import urlencode

from ..models import Shop
from . import _html, _listing

SHOP = Shop("plastinka", "Фонотека", "https://plastinka.com", "schema_org")
LISTING = SHOP.base_url + "/lp/novii-vinil"


def parse(doc, url):
    rows = doc.select('.products-grid-item[data-type=lp]')
    offers = []
    for c in rows:
        condition = _html.text(c.select_one(".products-grid-item__params"))
        if not re.search(r"\bSS\s*/\s*SS\b", condition):
            continue
        artist = c["data-artist-name"]
        album = re.sub(r"\s+'\d\d$", "", _html.text(c.select_one(".products-grid-item__title")))
        offers.append(_listing.offer(url, c["data-id"], _listing.href(c, ".products-grid-item__title a"),
                      f"{artist} – {album}", _html.price(c.select_one("[itemprop=price]")["content"]),
                      bool(c.select_one('[itemprop=availability][href$="/InStock"]')), c.select_one("img"), artist))
    pager = doc.select_one(".pagination")
    following = None
    if pager and pager.select_one(".pagination__next:not(.disabled)"):
        page = int(_html.text(pager.select_one(".pagination__num--active")))
        following = LISTING + "?" + urlencode({"page": page + 1})
    return [c["data-id"] for c in rows], offers, following


def fetch(http, *, sections=None):
    return _listing.walk(http, LISTING, parse, sections)
