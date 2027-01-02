"""Customer: filter offers by deal type (Buy 1 Get 1, combo, % off…) and minimum discount. Deal types picked by the
owner show as they are; ones detected from the offer text are marked "auto" and explained as maybe not exact."""
import pytest
from playwright.sync_api import expect


def test_a_deal_chip_shows_only_that_deal_type(offers, page, api):
    offers.open()
    page.locator('#deal-chips [data-deal="combo"]').click()
    expect(page.locator('#deal-chips [data-deal="combo"]')).to_have_attribute("aria-pressed", "true")
    expect(offers.card("Evening egg puffs combo")).to_be_visible()
    expect(offers.card("Christmas plum cake festival")).to_have_count(0)
    assert api.calls("GET", "/offers")[-1].query.get("deal") == "combo"
    page.locator('#deal-chips [data-deal=""]').click()
    expect(offers.card("Christmas plum cake festival")).to_be_visible()


def test_a_minimum_discount_chip_keeps_bigger_discounts(offers, page, api):
    offers.open()
    page.locator('#deal-chips [data-min-pct="25"]').click()
    expect(offers.card("Christmas plum cake festival")).to_be_visible()
    expect(offers.card("Pongal silk saree sale")).to_be_visible()
    expect(offers.card("Evening egg puffs combo")).to_have_count(0)
    assert api.calls("GET", "/offers")[-1].query.get("min_discount") == "25"


def test_detected_deals_say_auto_and_explain_it(offers, page):
    offers.open()
    expect(offers.card("Christmas plum cake festival").locator(".deal-badge")).to_have_text("🏷️ 25% off")
    expect(offers.card("Christmas plum cake festival").locator(".deal-badge.auto")).to_have_count(0)
    auto = offers.card("Evening egg puffs combo").locator(".deal-badge.auto")
    expect(auto).to_contain_text("Combo")
    expect(auto).to_contain_text("auto")
    offers.card("Evening egg puffs combo").locator("[data-open]").first.click()
    expect(page.locator(".viewer .deal-note")).to_contain_text("may not be exact")


@pytest.mark.role("owner")
def test_owner_picks_deal_type_and_discount(offers, page):
    offers.open("?view=business")
    page.locator(".owner-offer").first.wait_for()
    page.locator(".panel [data-new-offer]").last.click()
    sheet = offers.sheet()
    expect(sheet.locator("#offer-deal option")).to_have_count(9)
    expect(sheet.locator("#offer-deal")).to_have_value("")
    sheet.locator("#offer-deal").select_option("bogo")
    sheet.locator("#offer-discount-pct").fill("50")
    expect(sheet.locator("#offer-deal")).to_have_value("bogo")
