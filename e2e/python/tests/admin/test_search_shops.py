"""Admin: search shops by name, owner e-mail, phone, PIN code or shop code."""
import pytest
from playwright.sync_api import expect

pytestmark = pytest.mark.role("admin")


def test_search_by_owner_email(offers, page, api):
    offers.open("?view=business")
    expect(page.locator("[data-shop-panel]")).to_have_count(2)
    search = page.locator("form[data-admin-search]")
    search.locator('input[name="q"]').fill("kumar.textiles@example.com")
    search.locator('button[type="submit"]').click()
    expect(page.locator("[data-shop-panel]")).to_have_count(1)
    expect(page.locator("[data-shop-panel] h2").first).to_have_text("🏪 Kumar Textiles")
    assert api.calls("GET", "/offers/owner")[-1].query == {"q": "kumar.textiles@example.com"}
    expect(page.locator('form[data-admin-search] input[name="q"]')).to_have_value("kumar.textiles@example.com")


def test_search_by_pin_code(offers, page):
    offers.open("?view=business")
    page.locator('form[data-admin-search] input[name="q"]').fill("636016")
    page.locator('form[data-admin-search] input[name="q"]').press("Enter")
    expect(page.locator("[data-shop-panel]")).to_have_count(1)
    expect(page.locator("[data-shop-panel]")).to_contain_text("Kumar Textiles")
