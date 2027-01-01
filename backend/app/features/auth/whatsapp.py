"""Sends WhatsApp sign-in codes through Meta's WhatsApp Cloud API (a dedicated number, no Business-app coexistence)."""
import logging

import httpx

from app.core.config import Settings
from app.features.auth.whatsapp_otp import otp_message

logger = logging.getLogger(__name__)
GRAPH_URL = "https://graph.facebook.com"

# Meta error codes that mean the person's number cannot get the message (not our setup).
RECIPIENT_ERRORS = {131026: "This number is not on WhatsApp. Use a number that has WhatsApp, or sign in with Google.",
                    131021: "This number cannot receive the code. Use your own WhatsApp number.",
                    131047: "We could not reach this WhatsApp number. Please try again in a few minutes."}
RATE_ERRORS = {130429, 131048, 131056, 80007}


class WhatsAppNotConfiguredError(Exception):
    """WHATSAPP_TOKEN / WHATSAPP_PHONE_NUMBER_ID / WHATSAPP_OTP_TEMPLATE are missing."""


class WhatsAppDeliveryError(Exception):
    """Meta refused or could not be reached. `message` is safe to show; `status` is the HTTP code to answer with."""

    def __init__(self, message: str, status: int = 502):
        super().__init__(message)
        self.status = status


def configured(settings: Settings) -> bool:
    return bool(settings.whatsapp_token and settings.whatsapp_phone_number_id and settings.whatsapp_otp_template)


async def send_otp(settings: Settings, to: str, code: str) -> str:
    """Send the code to `to` ('919876543210'); returns Meta's message id."""
    if not configured(settings):
        logger.error("WhatsApp sign-in is not configured (WHATSAPP_TOKEN, WHATSAPP_PHONE_NUMBER_ID, WHATSAPP_OTP_TEMPLATE)")
        raise WhatsAppNotConfiguredError("WhatsApp sign-in is not configured")
    url = f"{GRAPH_URL}/{settings.whatsapp_api_version}/{settings.whatsapp_phone_number_id}/messages"
    body = otp_message(to, code, settings.whatsapp_otp_template, settings.whatsapp_otp_language)
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.post(url, json=body, headers={"Authorization": f"Bearer {settings.whatsapp_token}"})
    except httpx.HTTPError as exc:
        logger.exception("Could not reach WhatsApp Cloud API")
        raise WhatsAppDeliveryError("WhatsApp is not reachable right now. Please try again.") from exc
    try:
        data = response.json()
    except ValueError:
        data = {}
    if response.is_error:
        error = data.get("error") or {}
        code_no = error.get("code")
        # Never log the code itself.
        logger.error("WhatsApp Cloud API refused the sign-in code (%s, code %s): %s", response.status_code, code_no,
                     str(error.get("message") or response.text)[:300])
        if code_no in RECIPIENT_ERRORS:
            raise WhatsAppDeliveryError(RECIPIENT_ERRORS[code_no], 400)
        if code_no in RATE_ERRORS:
            raise WhatsAppDeliveryError("Too many codes right now. Please wait a minute and try again.", 429)
        raise WhatsAppDeliveryError("We could not send the WhatsApp code. Please try again or sign in with Google.")
    return str(((data.get("messages") or [{}])[0]).get("id") or "")
