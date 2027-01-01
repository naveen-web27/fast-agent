"""WhatsApp sign-in helpers (standard library only): Indian mobile numbers and the Meta message body.

The API makes, sends and checks the code itself (login_service.py); see server_tokens.py for tokens and limits.
"""
from __future__ import annotations

import re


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
