"""Sends WhatsApp sign-in codes through Meta's WhatsApp Cloud API (a dedicated number, no Business-app coexistence)."""
import logging
import re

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


def setup_problem(settings: Settings) -> str | None:
    """A clear message for common setting mix-ups (Meta only answers "template does not exist"), else None."""
    template, language = settings.whatsapp_otp_template.strip(), settings.whatsapp_otp_language.strip()
    if template.isdigit():
        return (f"WHATSAPP_OTP_TEMPLATE is a number ({template}); it must be the template's name, e.g. "
                "rightoffers_login_code (WhatsApp Manager -> Message templates)")
    if not re.fullmatch(r"[a-z0-9_]{1,512}", template):
        return "WHATSAPP_OTP_TEMPLATE must be the template name: lowercase letters, digits and underscores only"
    if not re.fullmatch(r"[a-z]{2,3}(_[A-Z]{2})?", language):
        return f"WHATSAPP_OTP_LANGUAGE must be the template's language code, e.g. en_US or en (got {language!r})"
    if not settings.whatsapp_phone_number_id.strip().isdigit():
        return "WHATSAPP_PHONE_NUMBER_ID must be the numeric Phone number ID from WhatsApp -> API Setup, not the phone number"
    return None


async def send_otp(settings: Settings, to: str, code: str) -> str:
    """Send the code to `to` ('919876543210'); returns Meta's message id."""
    if not configured(settings):
        logger.error("WhatsApp sign-in is not configured (WHATSAPP_TOKEN, WHATSAPP_PHONE_NUMBER_ID, WHATSAPP_OTP_TEMPLATE)")
        raise WhatsAppNotConfiguredError("WhatsApp sign-in is not configured")
    if problem := setup_problem(settings):
        logger.error("WhatsApp sign-in setting problem: %s", problem)
        raise WhatsAppDeliveryError("WhatsApp sign-in is not set up correctly yet. Please sign in with Google for now.", 503)
    url = f"{GRAPH_URL}/{settings.whatsapp_api_version}/{settings.whatsapp_phone_number_id.strip()}/messages"
    body = otp_message(to, code, settings.whatsapp_otp_template.strip(), settings.whatsapp_otp_language.strip())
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
        if code_no == 132001:
            logger.error("Template %r in language %r is not approved in the WhatsApp account of this phone number: check "
                         "WHATSAPP_OTP_TEMPLATE / WHATSAPP_OTP_LANGUAGE against WhatsApp Manager -> Message templates",
                         settings.whatsapp_otp_template, settings.whatsapp_otp_language)
        if code_no in RATE_ERRORS:
            raise WhatsAppDeliveryError("Too many codes right now. Please wait a minute and try again.", 429)
        raise WhatsAppDeliveryError("We could not send the WhatsApp code. Please try again or sign in with Google.")
    return str(((data.get("messages") or [{}])[0]).get("id") or "")


async def send_message(settings: Settings, body: dict) -> tuple[bool, int | None]:
    """Sends one Cloud API message body (chatbot replies, offer messages): (sent, Meta error code). Errors are logged,
    never raised: a reply that cannot be sent must not make Meta retry the whole webhook."""
    if not (settings.whatsapp_token and settings.whatsapp_phone_number_id.strip().isdigit()):
        logger.error("WhatsApp cannot send: WHATSAPP_TOKEN / WHATSAPP_PHONE_NUMBER_ID are not set")
        return False, None
    url = f"{GRAPH_URL}/{settings.whatsapp_api_version}/{settings.whatsapp_phone_number_id.strip()}/messages"
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.post(url, json=body, headers={"Authorization": f"Bearer {settings.whatsapp_token}"})
    except httpx.HTTPError:
        logger.exception("Could not reach WhatsApp Cloud API")
        return False, None
    if response.is_error:
        try:
            error = (response.json() or {}).get("error") or {}
        except ValueError:
            error = {}
        logger.error("WhatsApp Cloud API refused a %s message (%s, code %s): %s", body.get("type"), response.status_code,
                     error.get("code"), str(error.get("message") or response.text)[:300])
        return False, error.get("code")
    return True, None
