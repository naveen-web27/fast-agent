"""Customer: the chosen town / PIN code is sent with every list so nearby shops come first."""
import pytest
from playwright.sync_api import expect

from support.pages import eventually

SALEM = {"pincode": "636001", "area": "Salem Town", "district": "Salem"}


def test_without_a_place_the_page_asks_for_the_area(offers, page):
    offers.open()
    expect(page.locator("#loc-prompt")).to_contain_text("Choose your area")
    expect(page.locator("#hero-town")).to_have_text("Namma Oorula Offers")


@pytest.mark.place(SALEM)
def test_saved_place_shows_town_and_asks_for_nearby_offers(offers, page, api):
    offers.open()
    expect(page.locator("#hero-town")).to_contain_text("Salem Town")
    expect(page.locator("#loc-prompt")).to_be_empty()
    eventually(page, lambda: len(api.calls("GET", "/offers")) > 0, message="feed request")
    feed = api.calls("GET", "/offers")[0].query
    assert feed["near"] == "636001" and feed["near_city"] == "Salem"
    eventually(page, lambda: len(api.calls("GET", "/offers/spotlight")) > 0, message="spotlight request")
    assert api.calls("GET", "/offers/spotlight")[0].query["near"] == "636001"
