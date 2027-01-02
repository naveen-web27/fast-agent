"""RightOffers weekly offer messages on WhatsApp (standard library only): who may get one, the message text and Meta's
template body.

Only numbers that said "send me offers" to the WhatsApp bot (and not STOP since) get these, at most once every
MIN_DAYS, and only when their postal district has offers that started in the last NEW_DAYS. Meta allows such messages
only with an approved Marketing template (after business verification), so sending stays off until
WHATSAPP_MARKETING_TEMPLATE is set. The template body has three variables:
  {{1}} area name, {{2}} number of new offers, {{3}} the top offer, e.g.
  "🔥 {{2}} new offers near {{1}} this week! Top pick: {{3}}. Tap See offers for all of them. Reply STOP to stop
  these messages."
"""
from __future__ import annotations

import re
from datetime import datetime, timedelta

MIN_DAYS = 6
NEW_DAYS = 7
# Stale "sending" campaigns (e.g. the server restarted) stop blocking a new one after this.
STALE_MINUTES = 60
SEND_PAUSE_SECONDS = 0.05
PARAM_MAX = 60


def clean_param(text: str | None, limit: int = PARAM_MAX) -> str:
    """Meta rejects template parameters with new lines, tabs or more than 4 spaces in a row."""
    value = re.sub(r"\s+", " ", (text or "").replace("\t", " ")).strip()
    return value if len(value) <= limit else value[: limit - 1].rstrip() + "…"


def highlight(title: str, discount_label: str | None, shop: str) -> str:
    """The top offer in one short line: "25% OFF · Plum cake at Anbu Bakery"."""
    offer = f"{discount_label} · {title}" if discount_label else title
    return clean_param(f"{offer} at {shop}")


def due(last_sent: datetime | None, now: datetime) -> bool:
    return last_sent is None or last_sent <= now - timedelta(days=MIN_DAYS)


def preview_text(area: str, count: int, top: str) -> str:
    """What the customer reads (the approved template's wording with the variables filled in)."""
    return (f"🔥 {count} new offers near {area} this week! Top pick: {top}. Tap See offers for all of them. "
            "Reply STOP to stop these messages.")


def template_message(to: str, template: str, language: str, area: str, count: int, top: str) -> dict:
    """Cloud API body for the approved Marketing template (three body variables, see the module notes)."""
    return {
        "messaging_product": "whatsapp",
        "recipient_type": "individual",
        "to": to,
        "type": "template",
        "template": {
            "name": template,
            "language": {"code": language},
            "components": [{"type": "body", "parameters": [
                {"type": "text", "text": clean_param(area)},
                {"type": "text", "text": str(count)},
                {"type": "text", "text": clean_param(top)},
            ]}],
        },
    }


def setup_problem(template: str, language: str, token: str, phone_number_id: str) -> str | None:
    """Why sending is off, in words for the admin screen (None = ready)."""
    if not template.strip():
        return ("Sending is off: it needs Meta business verification and an approved Marketing template. Then set "
                "WHATSAPP_MARKETING_TEMPLATE in Render.")
    if not re.fullmatch(r"[a-z0-9_]{1,512}", template.strip()):
        return "WHATSAPP_MARKETING_TEMPLATE must be the template's name (lowercase letters, digits, underscores)."
    if not re.fullmatch(r"[a-z]{2,3}(_[A-Z]{2})?", language.strip()):
        return "WHATSAPP_MARKETING_LANGUAGE must be the template's language code, e.g. en_US."
    if not token or not phone_number_id.strip().isdigit():
        return "WHATSAPP_TOKEN and WHATSAPP_PHONE_NUMBER_ID are needed to send."
    return None
