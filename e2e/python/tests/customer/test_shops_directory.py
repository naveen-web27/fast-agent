"""Customer: the "Shops & menus" directory — list, category filter and name search."""
import re

from playwright.sync_api import expect

from support.mock_api import Result
from support.pages import eventually


def test_lists_shops_with_live_offer_count(offers, page):
    offers.open("?view=shops")
    expect(page.locator("#view-shops")).to_be_visible()
    anbu = page.locator("#shop-grid .shop-card").filter(has_text="Anbu Bakery")
    expect(anbu).to_be_visible()
    expect(anbu).to_contain_text("2 offers")
    expect(page.locator("#shop-grid .shop-card").filter(has_text="Kumar Textiles")).to_be_visible()


def test_shops_tab_opens_directory(offers, page):
    offers.open()
    offers.nav("shops").click()
    expect(page).to_have_url(re.compile("view=shops"))
    expect(page.locator("#shop-grid .shop-card")).to_have_count(2)


def test_category_chip_and_name_search_narrow_the_list(offers, page, api):
    offers.open("?view=shops")
    page.locator('#shop-chips [data-cat="textiles"]').click()
    expect(page.locator("#shop-grid .shop-card")).to_have_count(1)
    expect(page.locator("#shop-grid")).to_contain_text("Kumar Textiles")
    page.locator('#shop-chips [data-cat=""]').click()
    page.locator("#shop-search").fill("anbu")
    page.locator("#shop-search").press("Enter")
    expect(page.locator("#shop-grid .shop-card")).to_have_count(1)
    expect(page.locator("#shop-grid")).to_contain_text("Anbu Bakery")
    eventually(page, lambda: api.calls("GET", "/offers/shops")[-1].query.get("q") == "anbu", message="q=anbu")


def test_server_error_shows_a_message(offers, page, api):
    # Production regression (Dec 2026): GET /offers/shops answered 500 for every request.
    api.override("GET", "/offers/shops", lambda request, role: Result(500, {"detail": "Internal Server Error"}))
    offers.open("?view=shops")
    expect(page.locator("#shop-grid .oo-empty")).to_be_visible()
