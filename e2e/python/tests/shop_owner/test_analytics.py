"""Shop owner: the sticky shop bar, the analytics sheet, and the poster maker that goes straight into a new offer."""
import pytest
from playwright.sync_api import expect

pytestmark = pytest.mark.role("owner")
ANBU = "11111111-1111-4111-8111-111111111111"


def test_shop_bar_stays_visible_while_scrolling(offers, page):
    offers.open("?view=business")
    bar = page.locator(f'[data-shop-panel="{ANBU}"] .shop-bar')
    expect(bar).to_contain_text("Anbu Bakery")
    page.locator(f'[data-shop-panel="{ANBU}"] [data-qr-panel]').scroll_into_view_if_needed()
    expect(bar).to_be_in_viewport()
    expect(bar.locator("[data-analytics]")).to_be_visible()


def test_owner_sees_shop_first_and_section_tabs_stay_visible(offers, page):
    offers.open("?view=business")
    expect(page.locator("#view-business .pitch-fold")).to_be_visible()
    expect(page.locator("#view-business .pitch-fold .biz-hero")).to_be_hidden()
    page.locator(f'[data-shop-panel="{ANBU}"] [data-qr-panel]').scroll_into_view_if_needed()
    expect(page.locator('.switcher [data-view="business"]')).to_be_in_viewport()


def test_analytics_shows_totals_funnel_hours_areas_and_past_offers(offers, page, api):
    offers.open("?view=business")
    page.locator(f'[data-shop-panel="{ANBU}"] .shop-bar [data-analytics]').click()
    sheet = offers.sheet()
    expect(sheet.locator("h2")).to_contain_text("Analytics · Anbu Bakery")
    expect(sheet.locator(".stats .stat")).to_have_count(4)
    expect(sheet.locator(".an-chart rect.b-views")).to_have_count(7)
    expect(sheet.locator(".an-step")).to_have_count(4)
    expect(sheet).to_contain_text("Busiest time: 7 pm")
    expect(sheet.locator(".an-areas")).to_contain_text("Salem")
    expect(sheet.locator(".an-offer")).to_have_count(2)
    expect(sheet.locator(".an-offer").nth(1)).to_contain_text("Deleted")
    assert api.calls("GET", f"/offers/owner/shops/{ANBU}/analytics")[0].query.get("days") == "30"
    sheet.locator('[data-an-days="7"]').click()
    expect(sheet.locator('[data-an-days="7"]')).to_have_attribute("aria-pressed", "true")
    assert api.calls("GET", f"/offers/owner/shops/{ANBU}/analytics")[1].query.get("days") == "7"


def test_poster_maker_opens_new_offer_form_with_the_poster(offers, page):
    offers.open("?view=business")
    page.locator(f'[data-shop-panel="{ANBU}"] .shop-bar [data-poster-maker]').click()
    sheet = offers.sheet()
    sheet.locator('[name="mk_title"]').fill("Plum cake ₹299")
    sheet.locator('[name="mk_discount"]').fill("25% OFF")
    sheet.locator("[data-maker-publish]").click()
    form = offers.sheet()
    expect(form.locator("h2")).to_contain_text("New offer · Anbu Bakery")
    expect(form.locator("#poster-drop img")).to_be_visible()
    expect(form.locator('input[name="title"]')).to_have_value("Plum cake ₹299")
    expect(form.locator('input[name="discount_label"]')).to_have_value("25% OFF")
