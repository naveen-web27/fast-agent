"""Firebase Cloud Messaging (HTTP v1) sender for RightOffers app notifications.

Signs in with the Firebase service-account key in FIREBASE_SERVICE_ACCOUNT (RS256 JWT -> one-hour access token, cached)
and sends one message per topic. Notifications are off while the setting is empty.
"""
from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta, timezone

import httpx

from app.core.config import Settings
from app.features.notifications import rules

logger = logging.getLogger(__name__)
FCM_SEND_URL = "https://fcm.googleapis.com/v1/projects/{project}/messages:send"


class PushUnavailableError(Exception):
    """FIREBASE_SERVICE_ACCOUNT is not set or not usable."""


class PushSendError(Exception):
    """Firebase refused the sign-in or the message."""


def _error_text(response: httpx.Response) -> str:
    try:
        return str(response.json().get("error", {}).get("message") or response.text)[:300]
    except ValueError:
        return response.text[:300]


class FcmSender:
    def __init__(self, info: dict):
        self._info = info
        self._token: str | None = None
        self._expires = datetime.min.replace(tzinfo=timezone.utc)
        self._lock = asyncio.Lock()

    async def _access_token(self, client: httpx.AsyncClient) -> str:
        async with self._lock:
            now = datetime.now(timezone.utc)
            if self._token and now < self._expires - timedelta(minutes=5):
                return self._token
            # Imported here so the rest of the app (and its tests) do not need cryptography.
            from cryptography.hazmat.primitives import hashes, serialization
            from cryptography.hazmat.primitives.asymmetric import padding

            try:
                key = serialization.load_pem_private_key(self._info["private_key"].encode(), password=None)
            except (ValueError, TypeError) as exc:
                raise PushUnavailableError("FIREBASE_SERVICE_ACCOUNT has an unreadable private_key") from exc
            signing_input = rules.jwt_signing_input(self._info, now)
            signature = key.sign(signing_input.encode("ascii"), padding.PKCS1v15(), hashes.SHA256())
            response = await client.post(self._info["token_uri"], data={
                "grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer",
                "assertion": rules.signed_jwt(signing_input, signature),
            })
            if response.status_code != 200:
                raise PushSendError(f"Firebase sign-in failed ({response.status_code}): {_error_text(response)}")
            body = response.json()
            self._token = body["access_token"]
            self._expires = now + timedelta(seconds=int(body.get("expires_in", 3600)))
            return self._token

    async def check(self) -> None:
        """Signs in once, so a bad key fails before anything is recorded as sent."""
        async with httpx.AsyncClient(timeout=15) as client:
            await self._access_token(client)

    async def send_all(self, messages: list[dict]) -> int:
        """Sends each message; returns how many Firebase accepted (failures are logged and skipped)."""
        sent = 0
        url = FCM_SEND_URL.format(project=self._info["project_id"])
        async with httpx.AsyncClient(timeout=15) as client:
            for message in messages:
                token = await self._access_token(client)
                response = await client.post(url, json=message, headers={"Authorization": "Bearer " + token})
                if response.status_code == 200:
                    sent += 1
                else:
                    logger.warning("FCM refused topic %s (%s): %s", message["message"].get("topic"), response.status_code,
                                   _error_text(response))
        return sent

    async def send(self, message: dict) -> None:
        if not await self.send_all([message]):
            raise PushSendError("Firebase did not accept the notification; see the server log for the reason.")


_senders: dict[str, FcmSender] = {}


def config_problem(settings: Settings) -> str | None:
    """Why notifications cannot be sent, or None when they can."""
    try:
        return None if rules.load_service_account(settings.firebase_service_account) else "FIREBASE_SERVICE_ACCOUNT is not set"
    except rules.RuleError as exc:
        return str(exc)


def get_sender(settings: Settings) -> FcmSender:
    raw = settings.firebase_service_account
    if raw not in _senders:
        try:
            info = rules.load_service_account(raw)
        except rules.RuleError as exc:
            raise PushUnavailableError(str(exc)) from exc
        if info is None:
            raise PushUnavailableError("Notifications are off: FIREBASE_SERVICE_ACCOUNT is not set")
        _senders[raw] = FcmSender(info)
    return _senders[raw]
