"""Customer: "My loyalty cards" — needs Google sign-in; shows the customer's shop cards."""
import pytest
from playwright.sync_api import expect


def test_visitor_is_asked_to_sign_in(offers, page, api):
    offers.open("?view=cards")
    expect(page.locator("#view-cards")).to_contain_text("Sign in to see your loyalty cards.")
    expect(page.locator("#my-cards")).to_be_hidden()
    assert api.calls("GET", "/offers/loyalty/cards") == []


@pytest.mark.role("customer")
def test_my_cards_button_opens_the_empty_list(offers, page):
    offers.open()
    page.locator("#account").click()
    expect(page.locator("#my-cards")).to_be_visible()
    page.locator("#my-cards").click()
    expect(page.locator("#view-cards h1")).to_have_text("🎟️ My loyalty cards")
    expect(page.locator("#view-cards")).to_contain_text("No cards yet")
