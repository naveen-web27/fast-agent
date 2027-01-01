"""Customer: sign in with Google from the top bar and sign out again."""
import re

import pytest
from playwright.sync_api import expect


def test_sign_in_starts_google_and_returns_to_same_page(offers, page):
    offers.open("?view=shops")
    page.locator("#login").click()
    calls = page.evaluate("window.__E2E_OAUTH_CALLS__")
    assert len(calls) == 1 and calls[0]["provider"] == "google"
    assert re.search(r"/pages/offers\.html$", calls[0]["options"]["redirectTo"])
    assert page.evaluate("sessionStorage.getItem('oor-offers-return')") == "?view=shops"


@pytest.mark.role("customer")
def test_sign_out_returns_to_visitor_view(offers, page):
    offers.open()
    expect(page.locator("#account")).to_be_visible()
    expect(page.locator("#login")).to_be_hidden()
    page.locator("#account").click()
    expect(page.locator("#account-menu")).to_contain_text("Signed in with Google")
    page.locator("#logout").click()
    expect(page.locator("#login")).to_be_visible()
    expect(page.locator("#account")).to_be_hidden()
    expect(page.locator("#my-cards")).to_be_hidden()


@pytest.mark.role("customer")
def test_offer_alerts_mobile_banner_is_saved(offers, page, api):
    offers.open()
    banner = page.locator("#member-slot .member-banner")
    expect(banner).to_be_visible()
    banner.locator('input[name="phone"]').fill("9876501234")
    banner.locator('button[type="submit"]').click()
    expect(offers.toast()).to_have_text("Saved ✓")
    expect(banner).to_have_count(0)
    assert api.calls("PUT", "/offers/member")[0].body["phone"] == "9876501234"
