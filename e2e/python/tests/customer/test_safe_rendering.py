"""Customer safety: text and links written by shop owners are shown as plain text, never run as code."""
from playwright.sync_api import expect

EVIL = '<img src=x onerror="window.__xss=1">'


def test_html_in_offer_and_shop_text_is_not_executed(offers, page, api):
    api.offers[0]["title"] = f"Big sale {EVIL}"
    api.offers[0]["details"] = "<script>window.__xss=2</script>"
    api.offers[0]["shop"] = {**api.offers[0]["shop"], "name": f"Shop {EVIL}"}
    offers.open()
    expect(page.locator("#grid .card").first.locator("h3")).to_have_text(f"Big sale {EVIL}")
    page.locator("#grid .card").first.locator(".poster").click()
    expect(offers.viewer().locator(".details")).to_have_text("<script>window.__xss=2</script>")
    assert page.evaluate("window.__xss") is None


def test_javascript_order_links_are_never_rendered(offers, page, api):
    api.offers[0]["order_url"] = "javascript:window.__xss=3"
    offers.open("?o=cakefest01")
    expect(offers.viewer()).to_be_visible()
    expect(offers.viewer().locator("[data-order]")).to_have_count(0)
    assert page.locator('a[href^="javascript:"]').count() == 0
