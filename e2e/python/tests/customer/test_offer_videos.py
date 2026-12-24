"""Customer: the "Offer videos" tab (YouTube Shorts / Instagram Reels from shops)."""
import re

import pytest
from playwright.sync_api import expect

from support.pages import eventually

LIKE = re.compile(r"/videos/[^/]+/like$")


def test_lists_live_videos_with_shop(offers, page):
    offers.open("?view=videos")
    expect(page.locator("#view-videos")).to_be_visible()
    reel = page.locator("#video-grid .reel").filter(has_text="Fresh cakes video")
    expect(reel).to_be_visible()
    expect(reel).to_contain_text("Anbu Bakery")


def test_tapping_a_video_plays_it_and_counts_the_play(offers, page, api):
    offers.open("?view=videos")
    page.locator("#video-grid .reel").first.click()
    expect(offers.sheet().locator("h2")).to_have_text("Fresh cakes video")
    expect(offers.sheet().locator("iframe")).to_have_attribute("src", re.compile(r"youtube-nocookie\.com/embed/e2eVideo01"))
    eventually(page, lambda: len(api.calls("POST", re.compile(r"/videos/[^/]+/play$"))) == 1, message="play event")


def test_liking_a_video_asks_visitor_to_sign_in(offers, page, api):
    offers.open("?view=videos")
    page.locator("#video-grid .reel").first.click()
    offers.sheet().locator("[data-video-like]").click()
    expect(offers.sheet()).to_contain_text("Sign in")
    assert api.calls("PUT", LIKE) == []


@pytest.mark.role("customer")
def test_customer_can_like_a_video(offers, page, api):
    offers.open("?view=videos")
    page.locator("#video-grid .reel").first.click()
    offers.sheet().locator("[data-video-like]").click()
    eventually(page, lambda: len(api.calls("PUT", LIKE)) == 1, message="video like")
    assert api.calls("PUT", LIKE)[0].body == {"liked": True}
