"""Shop owner: edit shop details."""
import pytest
from playwright.sync_api import expect

ANBU = "11111111-1111-4111-8111-111111111111"


@pytest.mark.role("owner")
def test_form_is_prefilled_and_saves_changes(offers, page, api):
    offers.open("?view=business")
    page.locator(f'[data-edit-shop="{ANBU}"]').click()
    sheet = offers.sheet()
    expect(sheet.locator("h2")).to_have_text("Edit shop details")
    expect(sheet.locator("#shop-name")).to_have_value("Anbu Bakery")
    expect(sheet.locator("#shop-phone")).to_have_value("9876543210")
    expect(sheet.locator("#shop-place")).to_have_value("Salem Town (636001)")
    sheet.locator("#shop-name").fill("Anbu Bakery & Cafe")
    sheet.locator('button[type="submit"]').click()
    expect(offers.toast()).to_have_text("Saved ✓")
    expect(page.locator("[data-shop-panel] h2").first).to_have_text("🏪 Anbu Bakery & Cafe")
    body = api.calls("PUT", f"/offers/owner/shops/{ANBU}")[0].body
    assert (body["name"], body["pincode"], body["area"]) == ("Anbu Bakery & Cafe", "636001", "Salem Town")
