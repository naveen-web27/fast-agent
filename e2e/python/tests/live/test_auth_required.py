"""LIVE: owner, admin and customer-only endpoints refuse calls without a valid Supabase token. Nothing is changed."""
import pytest

ID = "00000000-0000-4000-8000-000000000000"
PROTECTED = [
    ("GET", "/offers/owner", None),
    ("GET", f"/offers/votes?ids={ID}", None),
    ("GET", f"/offers/video-likes?ids={ID}", None),
    ("GET", "/offers/loyalty/cards", None),
    ("GET", f"/offers/owner/shops/{ID}/reviews", None),
    ("GET", f"/offers/owner/shops/{ID}/contacts", None),
    ("PUT", f"/offers/{ID}/vote", {"value": 1}),
    ("POST", f"/offers/{ID}/report", {"reason": "fake", "note": ""}),
    ("PUT", "/offers/member", {"phone": None}),
    ("POST", "/offers/owner/shops", {}),
    ("PUT", f"/offers/owner/shops/{ID}", {}),
    ("POST", f"/offers/owner/shops/{ID}/packs/grant", {"amount_paise": 0}),
    ("POST", "/offers/owner/packs/order", {"shop_id": ID}),
    ("DELETE", f"/offers/owner/offers/{ID}", None),
    # Platform-admin moderation API (admin/offers.html).
    ("GET", "/admin/offers", None),
    ("GET", "/admin/offers/summary", None),
    ("POST", f"/admin/offers/{ID}/status", {"status": "hidden"}),
]


@pytest.mark.parametrize("method,path,data", PROTECTED, ids=[f"{m} {p.split('?')[0]}" for m, p, _ in PROTECTED])
def test_needs_a_valid_token(live_api, method, path, data):
    no_token = live_api.fetch(f"/api/v1{path}", method=method, data=data)
    assert no_token.status == 401
    fake = live_api.fetch(f"/api/v1{path}", method=method, data=data, headers={"Authorization": "Bearer not-a-real-token"})
    assert fake.status == 401
    assert fake.json() == {"detail": "Invalid or expired access token"}
