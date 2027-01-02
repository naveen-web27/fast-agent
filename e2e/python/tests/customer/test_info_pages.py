"""Customer: About / Pricing / Contact pages, footer links, policy pages and the night theme."""
import re

from playwright.sync_api import expect


def test_about_shows_real_prices(offers, page):
    offers.open("?view=about")
    expect(page.locator("#view-about")).to_be_visible()
    expect(page.locator("#view-about")).to_contain_text("₹99")


def test_contact_shows_whatsapp_topics(offers, page):
    offers.open("?view=contact")
    expect(page.locator("#view-contact h1")).to_have_text("Contact us")
    expect(page.locator('#view-contact a[href^="https://wa.me/"]').first).to_be_visible()


def test_in_page_links_switch_views_and_back_returns(offers, page):
    offers.open()
    # The top links are hidden on phones (under 900px); the footer link is on every screen size.
    page.locator('footer a[data-goto="contact"]').first.click()
    expect(page.locator("#view-contact")).to_be_visible()
    expect(page).to_have_url(re.compile("view=contact"))
    page.go_back()
    expect(page.locator("#view-offers")).to_be_visible()


def test_footer_policy_links_exist(offers, page):
    offers.open()
    for href in ("/pages/terms.html", "/pages/refunds.html"):
        expect(page.locator(f'footer a[href="{href}"]')).to_have_count(1)
        assert page.request.get(f"{offers.base_url}{href}").status == 200


def test_night_mode_is_remembered(offers, page):
    offers.open()
    expect(page.locator("html")).to_have_attribute("data-theme", "light")
    page.locator("#theme").click()
    expect(page.locator("html")).to_have_attribute("data-theme", "night")
    page.reload()
    expect(page.locator("html")).to_have_attribute("data-theme", "night")
    expect(page.locator("#theme")).to_have_attribute("aria-pressed", "true")


def test_floating_help_opens_assistant_with_whatsapp_number(offers, page):
    offers.open()
    page.locator("#chat-open").click()
    expect(page.locator("#chat-panel a.chat-human")).to_have_attribute("href", re.compile(r"^https://wa\.me/916382595243"))
