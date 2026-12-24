"""Customer: narrow the feed by category chip and by text search."""
from playwright.sync_api import expect

from support.pages import eventually


def test_category_chip_filters_and_hides_banner(offers, page, api):
    offers.open()
    page.locator('#chips [data-cat="textiles"]').click()
    expect(page.locator('#chips [data-cat="textiles"]')).to_have_attribute("aria-pressed", "true")
    expect(offers.card("Pongal silk saree sale")).to_be_visible()
    expect(offers.card("Christmas plum cake festival")).to_have_count(0)
    expect(page.locator("#spotlight")).to_be_hidden()
    assert api.calls("GET", "/offers")[-1].query["category"] == "textiles"


def test_all_chip_brings_every_offer_back(offers, page):
    offers.open()
    page.locator('#chips [data-cat="textiles"]').click()
    expect(offers.card("Christmas plum cake festival")).to_have_count(0)
    page.locator('#chips [data-cat=""]').click()
    expect(offers.card("Christmas plum cake festival")).to_be_visible()


def test_search_finds_offers(offers, page, api):
    offers.open()
    page.locator("#search").fill("puffs")
    page.locator("#search").press("Enter")
    expect(offers.card("Evening egg puffs combo")).to_be_visible()
    expect(offers.card("Pongal silk saree sale")).to_have_count(0)
    eventually(page, lambda: api.calls("GET", "/offers")[-1].query.get("q") == "puffs", message="q=puffs")


def test_search_without_match_shows_empty_state(offers, page):
    offers.open()
    page.locator("#search").fill("no-such-offer-xyz")
    page.locator("#search").press("Enter")
    expect(page.locator("#grid .oo-empty")).to_contain_text("No offers yet")


def test_search_is_limited_to_80_characters(offers, page):
    offers.open()
    expect(page.locator("#search")).to_have_attribute("maxlength", "80")
