"""Shop owner: the "Shop owners" tab for someone not signed in — pricing pitch and Google sign-in."""
import re

from playwright.sync_api import expect


def test_shows_pitch_with_server_prices_and_google_sign_in(offers, page, api):
    offers.open("?view=business")
    root = page.locator("#view-business")
    expect(root.locator(".biz-hero")).to_be_visible()
    expect(root.locator(".price-tag")).to_contain_text("₹99")
    expect(root).to_contain_text("Sign in with Google to manage your shop and offers.")
    assert api.calls("GET", "/offers/owner") == []
    root.locator("[data-google]").click()
    assert page.evaluate("window.__E2E_OAUTH_CALLS__")[0]["provider"] == "google"


def test_footer_add_your_shop_opens_owner_tab(offers, page):
    offers.open()
    page.locator('footer a[data-goto="business"]').first.click()
    expect(page.locator("#view-business")).to_be_visible()
    expect(page).to_have_url(re.compile("view=business"))
