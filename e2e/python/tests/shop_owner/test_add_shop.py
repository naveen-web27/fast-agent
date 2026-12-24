"""Shop owner: a signed-in user with no shop adds their first shop."""
import pytest
from playwright.sync_api import expect

# A newly signed-in user has no shops yet (the "customer" account in the mock).
pytestmark = pytest.mark.role("customer")


def open_form(page, offers):
    offers.open("?view=business")
    page.locator("#view-business [data-new-shop]").click()
    expect(offers.sheet().locator("h2")).to_have_text("Add your shop")
    return offers.sheet()


def fill_basics(sheet, name="Selvi Stores", place="636001"):
    sheet.locator("#shop-name").fill(name)
    sheet.locator("#shop-phone").fill("9876512345")
    sheet.locator("#shop-address").fill("7 Market Street")
    sheet.locator("#shop-place").fill(place)


def test_new_owner_sees_pitch_and_add_button(offers, page):
    offers.open("?view=business")
    expect(page.locator("#view-business .biz-hero")).to_be_visible()
    expect(page.locator("#view-business [data-new-shop]")).to_have_text("Add your shop")
    expect(page.locator("#view-business")).to_contain_text("customer.e2e@example.com")


def test_place_is_required(offers, page, api):
    sheet = open_form(page, offers)
    fill_basics(sheet, place="")
    sheet.locator('button[type="submit"]').click()
    expect(sheet.locator(".error")).to_have_text("Type your town or PIN and pick it from the list.")
    assert api.calls("POST", "/offers/owner/shops") == []


def test_server_validation_errors_are_shown(offers, page):
    sheet = open_form(page, offers)
    fill_basics(sheet, name="S")
    sheet.locator('button[type="submit"]').click()
    expect(sheet.locator(".error")).to_have_text("Shop name is too short")
    expect(sheet.locator('button[type="submit"]')).to_be_enabled()


def test_saves_the_shop_and_shows_it(offers, page, api):
    sheet = open_form(page, offers)
    fill_basics(sheet)
    sheet.locator("#shop-category").select_option("grocery")
    sheet.locator("#shop-about").fill("Rice, dal and daily needs")
    sheet.locator('button[type="submit"]').click()
    expect(offers.toast()).to_have_text("Saved ✓")
    expect(page.locator("[data-shop-panel] h2").first).to_have_text("🏪 Selvi Stores")
    body = api.calls("POST", "/offers/owner/shops")[0].body
    expected = {"name": "Selvi Stores", "category": "grocery", "phone": "9876512345", "address": "7 Market Street",
                "pincode": "636001", "about": "Rice, dal and daily needs", "takes_orders": True, "owner_email": None}
    assert {key: body[key] for key in expected} == expected
