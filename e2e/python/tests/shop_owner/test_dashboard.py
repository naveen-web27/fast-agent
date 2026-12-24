"""Shop owner: the dashboard — own shop, stats, offers, menu, table QR; no admin tools."""
import re

import pytest
from playwright.sync_api import expect

from support.mock_api import Result

pytestmark = pytest.mark.role("owner")
ANBU = "11111111-1111-4111-8111-111111111111"


def test_shows_own_shop_with_stats_and_offers(offers, page, api):
    offers.open("?view=business")
    panel = page.locator(f'[data-shop-panel="{ANBU}"]')
    expect(panel.locator("h2").first).to_have_text("🏪 Anbu Bakery")
    expect(panel.locator(".stats")).to_contain_text("Views")
    expect(panel.locator(".owner-offer")).to_have_count(2)
    expect(panel.locator(".owner-offer").first).to_contain_text("Christmas plum cake festival")
    expect(panel.locator("[data-qr-panel]")).to_contain_text("Table QR")
    assert api.calls("GET", "/offers/owner")[0].role == "owner"


def test_shows_results_card_and_new_offer_button(offers, page):
    offers.open("?view=business")
    panel = page.locator("[data-shop-panel]").first
    expect(panel.locator(".proof")).to_contain_text("Your results so far")
    expect(panel.locator("[data-new-offer]").first).to_be_visible()


def test_has_no_admin_tools(offers, page):
    offers.open("?view=business")
    expect(page.locator("[data-shop-panel]").first).to_be_visible()
    for selector in (".admin-panel", "[data-grant]", "[data-banner]", "#shop-owner_email"):
        expect(page.locator(selector)).to_have_count(0)


def test_new_offer_form_requires_a_poster(offers, page, api):
    offers.open("?view=business")
    page.locator(".owner-offer").first.wait_for()
    page.locator(".panel [data-new-offer]").last.click()
    sheet = offers.sheet()
    expect(sheet.locator("h2")).to_contain_text("New offer · Anbu Bakery")
    sheet.locator('input[name="title"]').fill("Weekend cake offer")
    sheet.locator('button[type="submit"]').click()
    expect(sheet.locator(".error")).to_have_text("Choose a poster first.")
    assert api.calls("POST", re.compile(r"/offers/owner/shops/[^/]+/offers$")) == []


def test_dashboard_error_is_shown(offers, page, api):
    api.override("GET", "/offers/owner", lambda request, role: Result(503, {"detail": "Supabase authentication is not configured"}))
    offers.open("?view=business")
    expect(page.locator("#view-business .oo-empty")).to_have_text("Supabase authentication is not configured")
