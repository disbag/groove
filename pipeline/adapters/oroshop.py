"""Экземпляры на складе в Петербурге из данных, встроенных в публичный каталог."""
import json

from ..models import Shop
from . import _listing

SHOP = Shop("oroshop", "Oroshop", "https://oroshop.ru", "next_html")
LISTING = SHOP.base_url + "/catalog/in-stock"


def parse(doc, url):
    for script in doc.select("script"):
        raw = (script.string or "").strip()
        if raw.startswith("self.__next_f.push(") and "initialReleases" in raw:
            payload = json.loads(raw[len("self.__next_f.push("):].rstrip(";")[:-1])[1]
            pos = payload.find('{"initialReleases":')
            if pos >= 0:
                data, _ = json.JSONDecoder().raw_decode(payload[pos:])
                break
    else:
        raise ValueError("Oroshop: отсутствуют данные каталога")
    links = {a["href"].rsplit("-", 1)[-1]: a for a in doc.select('main article a[href^="/release/"]')}
    rows = data["initialReleases"]
    offers = []
    for r in rows:
        if r["mediaFormat"] != "VINYL" or r["isPreorder"] or r["source"] != "OWN":
            continue
        prices = [v["priceRub"] for v in r["availableOffers"]
                  if v["condition"] == "MINT" and v["availableQuantity"] > 0 and v["priceRub"]]
        if prices:
            link = links[r["id"][-8:]]["href"]
            offers.append(_listing.offer(url, r["id"], link, f'{r["artist"]} – {r["title"]}',
                          min(prices), True, artist=r["artist"], album=r["title"]))
            offers[-1].image_url = r.get("imageUrl")
    page = data["initialPage"]
    following = f"{LISTING}?page={page + 1}" if page * data["take"] < data["total"] else None
    return [r["id"] for r in rows], offers, following


def fetch(http, *, sections=None):
    return _listing.walk(http, LISTING, parse, sections)
