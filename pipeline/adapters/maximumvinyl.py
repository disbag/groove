from ..models import Shop
from . import _html, _listing

SHOP = Shop("maximumvinyl", "Maximum Vinyl", "https://maximumvinyl.ru", "html")
LISTING = SHOP.base_url + "/vinilovye-plastinki/novyj-vinil/"


def parse(doc, url):
    rows = doc.select(".product-card[data-product-id]")
    offers = []
    for c in rows:
        if not c.select_one('[itemprop=itemCondition][href$="/NewCondition"]'):
            continue
        name = c.select_one("[itemprop=name]")["content"].removeprefix("Виниловая пластинка ")
        offers.append(_listing.offer(url, c["data-product-id"], _listing.href(c, ".product-heading a"), name,
                      _html.price(c.select_one("[itemprop=price]")["content"]),
                      bool(c.select_one('[itemprop=availability][href$="/InStock"]')), c.select_one("img")))
    return [c["data-product-id"] for c in rows], offers, _listing.href(doc, 'link[rel=next],a[rel=next]')


def fetch(http, *, sections=None):
    return _listing.walk(http, LISTING, parse, sections)
