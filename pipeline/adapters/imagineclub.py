import re

from ..models import Shop
from . import _html, _listing

SHOP = Shop("imagineclub", "Imagine Club", "https://imagine-club.com", "drupal")
LISTING = SHOP.base_url + "/catalog?f%5B0%5D=field_condition_ref%3A24561"


def parse(doc, url):
    rows = doc.select(".node-disk[about]")
    offers = []
    for c in rows:
        if _html.text(c.select_one(".condition-catalog")).split("/")[0].strip() != "S":
            continue
        if not re.search(r'\blp\b|vinyl|\b[127]{1,2}"', _html.text(c.select_one(".field-name-info")), re.I):
            continue
        artist = _html.text(c.select_one(".field-name-field-artist-ref"))
        album = _html.text(c.select_one(".field-name-title"))
        form = c.select_one("form.commerce-add-to-cart")
        if form:
            offers.append(_listing.offer(url, form.select_one('[name=product_id]')["value"], c["about"],
                          f"{artist} – {album}", _html.price(_html.text(form.select_one("button"))),
                          "in-stock" in form.get("class", []), c.select_one("img"), artist, album))
    return [c["about"] for c in rows], offers, _listing.href(doc, "li.next a")


def fetch(http, *, sections=None):
    return _listing.walk(http, LISTING, parse, sections)
