from urllib.parse import parse_qs, urlsplit

from ..models import Shop
from . import _html, _listing

SHOP = Shop("ultrahd66", "Ультра (Екатеринбург)", "https://ultrahd66.ru", "html")
# Раздел, прямо обозначенный магазином как неигранные пластинки.
LISTING = SHOP.base_url + "/store/originalnye_plastiki_ne_igrannye_i_zapechatannye_mint_ss/"


def parse(doc, url):
    rows = doc.select(".uss_eshop_item")
    offers, ids = [], []
    for c in rows:
        link = _listing.href(c, ".uss_shop_name a")
        ids.append(link)
        buy = c.select_one(".add_to_cart[data-item-id]")
        if buy:
            offers.append(_listing.offer(url, buy["data-item-id"], link, _html.text(c.select_one(".uss_shop_name")),
                          _html.price(_html.text(c.select_one(".actual_price"))),
                          bool(c.select_one(".uss_shop_amount_left.availiable")) and "В наличии" in _html.text(c),
                          c.select_one(".pos_main_img")))
    page = int(parse_qs(urlsplit(url).query).get("page", ["1"])[0])
    following = next((a["href"] for a in doc.select('a[href*="page="]') if a.get_text(strip=True) == str(page + 1)), None)
    return ids, offers, following


def fetch(http, *, sections=None):
    return _listing.walk(http, LISTING, parse, sections)
