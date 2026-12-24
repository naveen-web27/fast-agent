"""Shop owner: the free "Create poster" maker is open to everyone; publishing needs sign-in."""
import re

from playwright.sync_api import expect


def test_anyone_can_open_the_poster_maker(offers, page):
    offers.open()
    offers.nav("poster").click()
    expect(page).to_have_url(re.compile("view=poster"))
    expect(page.locator("#view-poster h1")).to_have_text("Make an eye-catching offer poster in 1 minute")
    expect(page.locator("#view-poster canvas").first).to_be_visible()
    expect(page.locator("#view-poster [data-cta-publish]")).to_have_text("📣 Publish this offer")


def test_publishing_as_visitor_asks_for_sign_in(offers, page):
    offers.open("?view=poster")
    page.locator("#view-poster [data-cta-publish]").click()
    expect(offers.sheet()).to_contain_text("Google")
