"""WhatsApp sign-in codes: Supabase Send SMS hook checks and the Meta message body (standard library only).

Supabase Auth makes and checks the one-time code (phone sign-in and "verify my number"); its Send SMS hook calls
POST /api/v1/auth/hooks/send-sms, and RightConnect delivers the code as a WhatsApp authentication template.
"""
from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import re
from collections.abc import Mapping

# Standard Webhooks: reject hooks signed more than 5 minutes before or after now (replays).
SIGNATURE_TOLERANCE_SECONDS = 5 * 60


class HookSignatureError(ValueError):
    """The hook was not signed by Supabase with our secret (or is too old)."""


def hook_keys(secrets: str) -> list[bytes]:
    """Keys from SUPABASE_SMS_HOOK_SECRET: 'v1,whsec_<base64>' (several joined by '|' while rotating)."""
    keys = []
    for secret in (secrets or "").split("|"):
        value = secret.strip().removeprefix("v1,").removeprefix("whsec_")
        if not value:
            continue
        try:
            keys.append(base64.b64decode(value, validate=True))
        except (binascii.Error, ValueError) as exc:
            raise HookSignatureError("SUPABASE_SMS_HOOK_SECRET is not a valid v1,whsec_ secret") from exc
    return keys


def sign_hook(key: bytes, msg_id: str, timestamp: str, body: bytes) -> str:
    """The 'v1,<base64>' signature Supabase sends in webhook-signature."""
    digest = hmac.new(key, f"{msg_id}.{timestamp}.".encode() + body, hashlib.sha256).digest()
    return "v1," + base64.b64encode(digest).decode()


def verify_hook(secrets: str, headers: Mapping[str, str], body: bytes, now: float) -> None:
    """Raise HookSignatureError unless webhook-signature matches the body with one of our keys and is recent."""
    keys = hook_keys(secrets)
    if not keys:
        raise HookSignatureError("SUPABASE_SMS_HOOK_SECRET is not set")
    msg_id, timestamp, signatures = (headers.get("webhook-id"), headers.get("webhook-timestamp"),
                                     headers.get("webhook-signature"))
    if not msg_id or not timestamp or not signatures:
        raise HookSignatureError("Missing webhook headers")
    try:
        sent = int(timestamp)
    except ValueError as exc:
        raise HookSignatureError("Bad webhook timestamp") from exc
    if abs(now - sent) > SIGNATURE_TOLERANCE_SECONDS:
        raise HookSignatureError("Webhook timestamp is too old or in the future")
    offered = signatures.split()
    for key in keys:
        expected = sign_hook(key, msg_id, timestamp, body)
        if any(hmac.compare_digest(expected, candidate) for candidate in offered):
            return
    raise HookSignatureError("Webhook signature does not match")


def hook_target(event: Mapping) -> tuple[str | None, str | None]:
    """(phone the code goes to, code) from a Send SMS hook event. A number change sends to the new number."""
    sms = event.get("sms") or {}
    user = event.get("user") or {}
    return sms.get("phone") or user.get("new_phone") or user.get("phone") or None, sms.get("otp") or None


def indian_mobile(phone: str | None) -> str | None:
    """'+91 98765 43210' / '919876543210' -> '9876543210'; None if it is not an Indian mobile number."""
    digits = re.sub(r"\D", "", phone or "")
    if len(digits) == 12 and digits.startswith("91"):
        digits = digits[2:]
    return digits if re.fullmatch(r"[6-9][0-9]{9}", digits) else None


def whatsapp_to(phone: str | None) -> str | None:
    """The number in Meta's format ('919876543210'). Only Indian mobiles get codes, which also stops
    international message-pumping abuse."""
    mobile = indian_mobile(phone)
    return f"91{mobile}" if mobile else None


def otp_message(to: str, code: str, template: str, language: str) -> dict:
    """Cloud API body for a copy-code authentication template: the code goes in the body and the button."""
    if not re.fullmatch(r"[0-9A-Za-z]{4,15}", code or ""):
        raise ValueError("The one-time code must be 4-15 letters or digits")
    return {
        "messaging_product": "whatsapp",
        "recipient_type": "individual",
        "to": to,
        "type": "template",
        "template": {
            "name": template,
            "language": {"code": language},
            "components": [
                {"type": "body", "parameters": [{"type": "text", "text": code}]},
                {"type": "button", "sub_type": "url", "index": "0", "parameters": [{"type": "text", "text": code}]},
            ],
        },
    }


def hook_error(http_code: int, message: str) -> dict:
    """Supabase shows `message` to the person signing in and answers with `http_code`."""
    return {"error": {"http_code": http_code, "message": message}}
