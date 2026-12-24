"""Admin: add a shop on behalf of an owner (it moves to them when they sign in with that Gmail)."""
import pytest
from playwright.sync_api import expect


@pytest.mark.role("admin")
def test_shop_form_has_owner_email_and_sends_it(offers, page, api):
    offers.open("?view=business")
    page.locator(".admin-panel [data-new-shop]").click()
    sheet = offers.sheet()
    expect(sheet.locator("#shop-owner_email")).to_be_visible()
    sheet.locator("#shop-name").fill("Murugan Mobiles")
    sheet.locator("#shop-category").select_option("mobile")
    sheet.locator("#shop-phone").fill("9845012345")
    sheet.locator("#shop-address").fill("22 Bus Stand Road")
    sheet.locator("#shop-place").fill("636001")
    sheet.locator("#shop-owner_email").fill("murugan.mobiles@gmail.com")
    sheet.locator('button[type="submit"]').click()
    expect(offers.toast()).to_have_text("Saved ✓")
    panel = page.locator("[data-shop-panel]").filter(has_text="Murugan Mobiles")
    expect(panel.locator(".owner-line")).to_contain_text("murugan.mobiles@gmail.com")
    expect(panel.locator(".owner-line")).to_contain_text("Waiting for owner to sign in")
    body = api.calls("POST", "/offers/owner/shops")[0].body
    assert (body["name"], body["owner_email"]) == ("Murugan Mobiles", "murugan.mobiles@gmail.com")
