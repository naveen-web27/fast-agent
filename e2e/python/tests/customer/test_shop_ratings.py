"""Customer: public star ratings appear only for shops whose owner turned them on (the API sends them with 3+ reviews),
and the shops directory can show only 4+ rated shops. Owners switch it on in Edit shop."""
import re

import pytest
from playwright.sync_api import expect

from support.pages import eventually

SHOP_PUT = re.compile(r"/offers/owner/shops/[^/]+$")


def test_only_shops_showing_their_rating_have_stars(offers, page):
    offers.open("?view=shops")
    expect(page.locator("#view-shops").get_by_text("Anbu Bakery").first).to_be_visible()
    expect(page.locator(".rating-badge").first).to_contain_text("★ 4.6")
    expect(page.locator(".rating-badge")).to_have_count(1)


def test_top_rated_keeps_only_well_rated_shops(offers, page, api):
    offers.open("?view=shops")
    page.locator("#shop-chips [data-top-rated]").click()
    expect(page.locator("#shop-chips [data-top-rated]")).to_have_attribute("aria-pressed", "true")
    assert api.calls("GET", "/offers/shops")[-1].query.get("min_rating") == "4"
    expect(page.locator("#view-shops").get_by_text("Kumar Textiles")).to_have_count(0)


def test_offer_cards_show_stars_next_to_the_area(offers):
    offers.open()
    expect(offers.card("Christmas plum cake festival").locator(".shop-link small")).to_contain_text("★ 4.6")
    expect(offers.card("Pongal silk saree sale").locator(".shop-link small")).not_to_contain_text("★")


@pytest.mark.role("owner")
def test_owner_turns_on_star_rating_in_edit_shop(offers, page, api):
    offers.open("?view=business")
    page.locator("[data-shop-panel] [data-edit-shop]").first.click()
    sheet = offers.sheet()
    expect(sheet).to_contain_text("Review text stays private")
    sheet.locator('[name="show_rating"]').check()
    sheet.locator('button[type="submit"]').click()
    eventually(page, lambda: len(api.calls("PUT", SHOP_PUT)) == 1)
    assert api.calls("PUT", SHOP_PUT)[0].body["show_rating"] is True
