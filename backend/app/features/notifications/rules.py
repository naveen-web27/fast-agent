"""RightOffers app notification rules (standard library only, so they are unit-tested without the app's packages).

Phones subscribe in the Android app to the Firebase topics "everyone" and "area-<first 3 PIN digits>" (the India Post
sorting district, the same "near you" rule as the offers feed). The backend sends one message per topic.
"""
from __future__ import annotations

import base64
import json
import re
from datetime import date, datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))
EVERYONE_TOPIC = "everyone"
FCM_SCOPE = "https://www.googleapis.com/auth/firebase.messaging"
# How long Firebase keeps trying to deliver to a phone that is off; a morning summary is stale by the evening.
DIGEST_TTL_SECONDS = 12 * 3600
BROADCAST_TTL_SECONDS = 24 * 3600
# The summary is sent only within this many hours after its hour, so a server that was down all morning does not
# announce "today's" offers late at night.
DIGEST_WINDOW_HOURS = 3
MAX_TITLE = 65
MAX_BODY = 240
NEW_OFFER_HOURS = 24
PINCODE = re.compile(r"^[1-9][0-9]{5}$")


class RuleError(ValueError):
    """Input that cannot be sent (shown to the admin)."""


def india_date(now: datetime) -> date:
    return now.astimezone(IST).date()


def digest_due(now: datetime, hour: int) -> bool:
    """True from `hour` (India time) for DIGEST_WINDOW_HOURS hours."""
    local_hour = now.astimezone(IST).hour
    return hour <= local_hour < hour + DIGEST_WINDOW_HOURS


def area_topic(pincode: str) -> str:
    """Firebase topic for a PIN code's sorting district, e.g. 636001 -> area-636."""
    if not PINCODE.fullmatch(pincode or ""):
        raise RuleError("Enter a valid 6-digit PIN code")
    return f"area-{pincode[:3]}"


def clean_text(value: str | None, limit: int, field: str) -> str:
    text = re.sub(r"\s+", " ", value or "").strip()
    if not text:
        raise RuleError(f"{field} is required")
    if len(text) > limit:
        raise RuleError(f"{field} must be at most {limit} characters")
    return text


def digest_message(count: int, shop_names: list[str]) -> tuple[str, str]:
    """Title and text of one district's morning summary."""
    title = "🔥 1 new offer near you today" if count == 1 else f"🔥 {count} new offers near you today"
    names: list[str] = []
    for name in shop_names:
        name = re.sub(r"\s+", " ", name).strip()
        if name and name.lower() not in (seen.lower() for seen in names):
            names.append(name[:30])
        if len(names) == 2:
            break
    others = count - len(names)
    if not names:
        body = "Tap to see today's offers from shops near you."
    elif others > 0:
        body = f"{', '.join(names)} and {others} more. Tap to see them."
    else:
        body = f"{' and '.join(names)}. Tap to see {'it' if count == 1 else 'them'}."
    return title, body[:MAX_BODY]


def fcm_message(topic: str, title: str, body: str, url: str, ttl_seconds: int, collapse_key: str) -> dict:
    """FCM HTTP v1 request body. Data-only, so the app always builds the notification (channel, icon, tap target)."""
    return {
        "message": {
            "topic": topic,
            "data": {"title": title, "body": body, "url": url},
            "android": {"priority": "high", "ttl": f"{ttl_seconds}s", "collapse_key": collapse_key},
        }
    }


def load_service_account(raw: str) -> dict | None:
    """Firebase service-account key from FIREBASE_SERVICE_ACCOUNT: the JSON itself or base64 of it; None if unset."""
    raw = (raw or "").strip()
    if not raw:
        return None
    if not raw.startswith("{"):
        try:
            raw = base64.b64decode(raw, validate=True).decode("utf-8")
        except (ValueError, UnicodeDecodeError) as exc:
            raise RuleError("FIREBASE_SERVICE_ACCOUNT is neither JSON nor base64 JSON") from exc
    try:
        info = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise RuleError("FIREBASE_SERVICE_ACCOUNT is not valid JSON") from exc
    missing = [key for key in ("project_id", "client_email", "private_key") if not info.get(key)]
    if missing:
        raise RuleError(f"FIREBASE_SERVICE_ACCOUNT is missing {', '.join(missing)}")
    info.setdefault("token_uri", "https://oauth2.googleapis.com/token")
    return info


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def jwt_signing_input(info: dict, now: datetime) -> str:
    """Header.claims part of the RS256 JWT that is exchanged for a Firebase access token (valid one hour)."""
    issued = int(now.timestamp())
    header = {"alg": "RS256", "typ": "JWT"}
    if info.get("private_key_id"):
        header["kid"] = info["private_key_id"]
    claims = {"iss": info["client_email"], "scope": FCM_SCOPE, "aud": info["token_uri"], "iat": issued, "exp": issued + 3600}
    return f"{_b64url(json.dumps(header, separators=(',', ':')).encode())}.{_b64url(json.dumps(claims, separators=(',', ':')).encode())}"


def signed_jwt(signing_input: str, signature: bytes) -> str:
    return f"{signing_input}.{_b64url(signature)}"
