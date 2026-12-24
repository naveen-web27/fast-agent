"""LIVE: bad input is rejected with 4xx (never a 500), and oversized bodies are refused before reaching the app."""
from urllib.parse import quote

import pytest

API = "/api/v1/offers"
BAD_QUERIES = ["page_size=31", "page=0", "page=201", "near=12", "near=012345", "category=bogus", "tab=bogus", "q=" + "x" * 81]


@pytest.mark.parametrize("query", BAD_QUERIES, ids=[q[:20] for q in BAD_QUERIES])
def test_bad_feed_query_is_422(live_api, query):
    assert live_api.get(f"{API}?{query}").status == 422


def test_malformed_slugs_and_ids_are_rejected(live_api):
    for path in (f"{API}/shops/AB", f"{API}/o/{quote('<script>')}", f"{API}/posters/not-a-uuid", f"{API}/qr/a"):
        assert live_api.get(path).status in (404, 422), path


def test_event_counters_reject_bad_lists(live_api):
    ids = [f"00000000-0000-4000-8000-{i:012d}" for i in range(31)]
    assert live_api.post(f"{API}/events", data={}).status == 422
    assert live_api.post(f"{API}/events", data={"kind": "view", "offer_ids": ids}).status == 422
    assert live_api.post(f"{API}/events", data={"kind": "hack", "offer_ids": ids[:1]}).status == 422


def test_review_with_out_of_range_rating_is_rejected(live_api):
    assert live_api.post(f"{API}/qr/zzzzzzzz9/reviews", data={"rating": 9}).status == 422


def test_bodies_over_1mb_are_refused(live_api):
    body = '{"kind":"view","pad":"' + "x" * 1_100_000 + '"}'
    response = live_api.post(f"{API}/events", headers={"Content-Type": "application/json"}, data=body)
    assert response.status == 413
