"""LIVE (opt-in): rate limits really trigger. Sends bursts, so your IP may be blocked for up to 15 minutes afterwards.
Never runs against production. Run: E2E_RATE_LIMIT_TESTS=1 LIVE_BASE_URL=http://127.0.0.1:8000 pytest tests/live/test_rate_limits.py"""
import pytest

from support.env import IS_PRODUCTION, LIVE_BASE_URL, RATE_LIMIT_TESTS

pytestmark = [
    pytest.mark.skipif(not RATE_LIMIT_TESTS, reason="set E2E_RATE_LIMIT_TESTS=1 to run"),
    pytest.mark.skipif(IS_PRODUCTION, reason="never burst-test production: it would block real customers sharing your IP"),
]


def test_event_counters_stop_at_60_a_minute_with_retry_after(live_api):
    limited = None
    for _ in range(70):
        # An invalid body is enough: limits are checked before validation, and nothing is written.
        response = live_api.post("/api/v1/offers/events", data={})
        if response.status == 429:
            limited = response
            break
        assert response.status == 422
    assert limited is not None, (
        "no 429 after 70 requests. If you are on a corporate proxy/VPN (e.g. Zscaler) your requests leave through several "
        "public IPs, each with its own limit; run this from a normal connection (home Wi-Fi, mobile hotspot).")
    assert int(limited.headers["retry-after"]) > 0
    assert limited.json() == {"detail": "Too many requests. Please slow down and try again shortly."}


def test_api_calls_without_user_agent_are_refused(playwright):
    bare = playwright.request.new_context(base_url=LIVE_BASE_URL, extra_http_headers={"User-Agent": ""})
    try:
        assert bare.get("/api/v1/offers/config").status == 403
    finally:
        bare.dispose()
