"""Customer: liking and disliking offers. Visitors are asked to sign in (stops fake likes); customers' likes are saved."""
import re

import pytest
from playwright.sync_api import expect

from support.mock_api import Result
from support.pages import eventually

VOTE = re.compile(r"/vote$")


def test_visitor_is_asked_to_sign_in_and_nothing_is_sent(offers, page, api):
    offers.open()
    offers.card("Christmas plum cake festival").locator("[data-like]").click()
    expect(offers.sheet()).to_contain_text("Sign in with Google to like or report")
    assert api.calls("PUT", VOTE) == []
    offers.sheet().locator("[data-google]").click()
    oauth = page.evaluate("window.__E2E_OAUTH_CALLS__")
    assert oauth[0]["provider"] == "google"
    assert "/pages/offers.html" in oauth[0]["options"]["redirectTo"]


@pytest.mark.role("customer")
def test_like_adds_one_and_second_tap_removes_it(offers, api):
    offers.open()
    like = offers.card("Christmas plum cake festival").locator("[data-like]")
    expect(like).to_contain_text("12")
    like.click()
    expect(like).to_have_attribute("aria-pressed", "true")
    expect(like).to_contain_text("13")
    assert api.calls("PUT", "/offers/aaaaaaaa-0000-4000-8000-000000000001/vote")[0].body == {"value": 1}
    like.click()
    expect(like).to_have_attribute("aria-pressed", "false")
    expect(like).to_contain_text("12")
    assert api.calls("PUT", VOTE)[-1].body == {"value": 0}


@pytest.mark.role("customer")
def test_vote_is_sent_with_the_access_token(offers, page, api):
    offers.open()
    offers.card("Pongal silk saree sale").locator("[data-like]").click()
    eventually(page, lambda: len(api.calls("PUT", VOTE)) == 1, message="vote")
    assert api.calls("PUT", VOTE)[0].role == "customer"


@pytest.mark.role("customer")
def test_dislike_is_saved_without_public_count(offers, api):
    offers.open()
    offers.card("Pongal silk saree sale").locator(".poster").click()
    dislike = offers.viewer().locator("[data-dislike]")
    dislike.click()
    expect(dislike).to_have_attribute("aria-pressed", "true")
    expect(dislike).not_to_contain_text(re.compile(r"\d"))
    assert api.calls("PUT", VOTE)[-1].body == {"value": -1}


@pytest.mark.role("customer")
def test_expired_session_asks_to_sign_in_again(offers, api):
    api.override("PUT", VOTE, lambda request, role: Result(401, {"detail": "Invalid or expired access token"}))
    offers.open()
    offers.card("Christmas plum cake festival").locator("[data-like]").click()
    expect(offers.sheet()).to_contain_text("Sign in")
