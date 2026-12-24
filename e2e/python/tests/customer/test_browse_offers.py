"""Customer: the offers feed loads without login — big banner, ticker, offer cards, sort tabs and empty/error states."""
import re

from playwright.sync_api import expect

from support.mock_api import Result
from support.pages import eventually


def test_shows_live_offer_cards_without_signing_in(offers, page):
    offers.open()
    expect(page).to_have_title(re.compile("RightOffers"))
    for title in ("Christmas plum cake festival", "Evening egg puffs combo", "Pongal silk saree sale"):
        expect(offers.card(title)).to_be_visible()
    expect(offers.card("Christmas plum cake festival")).to_contain_text("Anbu Bakery")
    expect(offers.card("Christmas plum cake festival").locator(".badge")).to_have_text("25% OFF")
    expect(page.locator("#login")).to_be_visible()


def test_shows_live_count_sponsored_banner_and_ticker(offers, page):
    offers.open()
    expect(page.locator("#hero-stats")).to_contain_text("3")
    expect(page.locator("#spotlight")).to_be_visible()
    expect(page.locator("#spotlight")).to_contain_text("Christmas plum cake festival")
    expect(page.locator("#ticker")).to_be_visible()


def test_marks_offer_ending_within_a_day(offers):
    offers.open()
    expect(offers.card("Evening egg puffs combo").locator(".flag.urgent")).to_be_visible()


def test_has_every_sort_tab_and_requests_the_chosen_tab(offers, page, api):
    offers.open()
    for tab in ("trending", "live", "new", "ending", "liked", "festival"):
        expect(page.locator(f'#tabs [data-tab="{tab}"]')).to_be_visible()
    page.locator('#tabs [data-tab="ending"]').click()
    expect(page.locator('#tabs [data-tab="ending"]')).to_have_attribute("aria-pressed", "true")
    expect(offers.card("Evening egg puffs combo")).to_be_visible()
    expect(offers.card("Pongal silk saree sale")).to_have_count(0)
    eventually(page, lambda: any(call.query.get("tab") == "ending" for call in api.calls("GET", "/offers")), message="tab=ending")


def test_empty_feed_offers_add_your_shop(offers, page, api):
    empty = Result(200, {"results": [], "total": 0, "page": 1, "page_size": 12})
    api.override("GET", "/offers", lambda request, role: empty)
    api.override("GET", "/offers/videos", lambda request, role: empty)
    offers.open()
    expect(page.locator("#grid .oo-empty")).to_contain_text("No offers yet")
    page.locator('#grid [data-goto="business"]').click()
    expect(page.locator("#view-business")).to_be_visible()


def test_api_failure_shows_an_error_message(offers, page, api):
    api.override("GET", "/offers", lambda request, role: Result(500, {"detail": "Internal Server Error"}))
    offers.open()
    expect(page.locator("#grid .oo-empty")).to_contain_text("Something went wrong")
