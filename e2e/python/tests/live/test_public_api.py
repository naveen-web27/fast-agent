"""LIVE: public RightOffers API answers with the documented shapes. Read-only."""
import json
from datetime import datetime, timezone

import pytest

API = "/api/v1/offers"


def test_config_returns_prices_and_limits(live_api):
    response = live_api.get(f"{API}/config")
    assert response.status == 200
    config = response.json()
    for key in ("available", "pack_amount_paise", "pack_days", "free_publishes", "boost_amount_paise", "qr_amount_paise",
                "max_days", "categories", "festivals", "max_poster_kb"):
        assert key in config, key
    assert config["pack_amount_paise"] > 0 and "food" in config["categories"]


def test_feed_returns_live_offers_without_private_data(live_api):
    response = live_api.get(f"{API}?page_size=5&tab=trending")
    assert response.status == 200
    page = response.json()
    assert page["page"] == 1 and page["page_size"] == 5 and len(page["results"]) <= 5
    for offer in page["results"]:
        assert offer["slug"] and offer["shop"]["name"]
        assert datetime.fromisoformat(offer["ends_at"].replace("Z", "+00:00")) > datetime.now(timezone.utc)
        assert "phone" not in offer["shop"]
        assert "owner_email" not in json.dumps(offer) and "auth_id" not in json.dumps(offer)


@pytest.mark.parametrize("tab", ["trending", "live", "new", "ending", "liked", "festival"])
def test_every_tab_works(live_api, tab):
    assert live_api.get(f"{API}?tab={tab}&page_size=1").status == 200


@pytest.mark.parametrize("query", ["", "?page_size=18", "?category=food", "?q=a", "?near=636001&near_city=Salem"])
def test_shops_directory_answers_200(live_api, query):
    response = live_api.get(f"{API}/shops{query}")
    assert response.status == 200, f"/offers/shops{query} -> {response.status}"
    for shop in response.json()["results"]:
        for key in ("slug", "name", "phone", "takes_orders", "home_delivery", "table_booking", "order_note", "offer_count"):
            assert key in shop, key


def test_shop_from_directory_opens(live_api):
    listing = live_api.get(f"{API}/shops?page_size=1")
    assert listing.status == 200
    shops = listing.json()["results"]
    if not shops:
        pytest.skip("no shops in this environment")
    response = live_api.get(f"{API}/shops/{shops[0]['slug']}")
    assert response.status == 200
    assert isinstance(response.json()["offers"], list) and isinstance(response.json()["menu"], list)


def test_spotlight_and_videos_answer(live_api):
    assert live_api.get(f"{API}/spotlight?near=636001").status == 200
    videos = live_api.get(f"{API}/videos?page_size=3")
    assert videos.status == 200 and "results" in videos.json()


@pytest.mark.parametrize("path,detail", [
    (f"{API}/o/zzzzzzzz9", "This offer has ended or was removed."),
    (f"{API}/shops/zzzzzzzz9", "Shop not found"),
    (f"{API}/qr/zzzzzzzz9", "This QR code is not active."),
])
def test_unknown_codes_answer_404_json(live_api, path, detail):
    response = live_api.get(path)
    assert response.status == 404 and response.json() == {"detail": detail}


def test_health(live_api):
    assert live_api.get("/api/v1/health").status == 200
