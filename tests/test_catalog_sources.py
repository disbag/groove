import json

import pytest

from pipeline.adapters import _html, maximumvinyl, oroshop, plastinka, vinyloman


def test_oroshop_selects_price_of_available_mint_copy():
    row = {"id": "abcdefgh01234567", "source": "OWN", "mediaFormat": "VINYL", "isPreorder": False,
           "artist": "Artist", "title": "Title", "availableOffers": [
               {"condition": "NM", "availableQuantity": 2, "priceRub": 1000},
               {"condition": "MINT", "availableQuantity": 0, "priceRub": 2000},
               {"condition": "MINT", "availableQuantity": 1, "priceRub": 3500}]}
    page = {"initialReleases": [row], "take": 48, "total": 1, "initialPage": 1}
    payload = json.dumps([1, json.dumps(page, separators=(",", ":"))])
    doc = _html.soup(f'<main><article><a href="/release/a-01234567"></a></article></main>'
                     f'<script>self.__next_f.push({payload})</script>')
    _, offers, following = oroshop.parse(doc, oroshop.LISTING)
    assert following is None and offers[0].price == 3500


@pytest.mark.parametrize("module,html", [
    (maximumvinyl, '<article class="product-card" data-product-id="1">'
                   '<link itemprop="itemCondition" href="https://schema.org/UsedCondition"></article>'),
    (plastinka, '<div class="products-grid-item" data-id="1" data-type="lp">'
                '<div class="products-grid-item__params">NM/NM</div></div>'),
])
def test_used_records_do_not_enter_catalog(module, html):
    ids, offers, _ = module.parse(_html.soup(html), module.LISTING)
    assert ids == ["1"] and offers == []


def test_vinyloman_preserves_leading_zero_in_barcode():
    assert vinyloman.cell("0801061026011") == "0801061026011"
    assert vinyloman.cell(8893971084344.0) == "8893971084344"
