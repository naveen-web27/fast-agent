"""Admin: platform admins see every shop with owner e-mail and claim status, plus the admin tools."""
import pytest
from playwright.sync_api import expect

pytestmark = pytest.mark.role("admin")
ANBU = '[data-shop-panel="11111111-1111-4111-8111-111111111111"]'
KUMAR = '[data-shop-panel="22222222-2222-4222-8222-222222222222"]'


def test_shows_admin_panel_and_all_shops(offers, page):
    offers.open("?view=business")
    expect(page.locator(".admin-panel h2")).to_have_text("🛠 Admin: manage shops")
    expect(page.locator("[data-shop-panel]")).to_have_count(2)
    expect(page.locator("#view-business .biz-hero")).to_have_count(0)


def test_shows_owner_email_and_claim_status(offers, page):
    offers.open("?view=business")
    expect(page.locator(f"{ANBU} .owner-line")).to_contain_text("owner.e2e@example.com")
    expect(page.locator(f"{ANBU} .owner-line")).to_contain_text("✅ Owner signed in")
    expect(page.locator(f"{KUMAR} .owner-line")).to_contain_text("kumar.textiles@example.com")
    expect(page.locator(f"{KUMAR} .owner-line")).to_contain_text("⏳ Waiting for owner to sign in")


def test_has_admin_tools_and_no_owner_payment_prompts(offers, page):
    offers.open("?view=business")
    anbu = page.locator(ANBU)
    expect(anbu.locator("[data-grant]")).to_be_visible()
    expect(anbu.locator("[data-banner]").first).to_be_visible()
    expect(anbu.locator("[data-grant-qr]")).to_be_visible()
    expect(anbu.locator(".proof")).to_have_count(0)
    expect(anbu.locator("[data-qr-buy]")).to_have_count(0)
