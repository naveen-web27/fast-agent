"""RightConnect's own sign-in tokens and WhatsApp codes (standard library only).

WhatsApp sign-in runs entirely on this server: it makes the 6-digit code, sends it on WhatsApp, checks it and issues its
own session. Nothing depends on Supabase Auth, so accounts move with the database (plain tables `auth_logins`,
`auth_codes`, `auth_sessions`). Google sign-in still uses Supabase for now; both kinds of token are accepted.

* Access token: a JWT (HS256) signed with AUTH_TOKEN_SECRET, valid ACCESS_SECONDS. Checked locally on every request
  (no network call). Claims: iss, aud, sub (auth user id), sid (session id), mob (WhatsApp mobile), iat, exp.
* Refresh token: 32 random bytes, stored only as a SHA-256 hash; rotated on every use.
* Codes: 6 random digits, stored as HMAC-SHA256(secret, code id + mobile + code); 10 minutes; 5 wrong tries.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta

ISSUER = "rightconnect"
AUDIENCE = "rightconnect-api"
ACCESS_SECONDS = 60 * 60
SESSION_DAYS = 60
# A refresh token that was just rotated still works this long, so two tabs refreshing together do not sign out.
ROTATION_GRACE_SECONDS = 60
CODE_DIGITS = 6
CODE_SECONDS = 10 * 60
CODE_MAX_TRIES = 5
# Per mobile: one code per RESEND_SECONDS, at most HOURLY_CODES an hour and DAILY_CODES a day.
RESEND_SECONDS = 30
HOURLY_CODES = 5
DAILY_CODES = 10
MIN_SECRET_LENGTH = 32


class TokenError(ValueError):
    """Not one of our tokens, a bad signature, or expired."""


class CodeLimitError(Exception):
    """Too many codes for this number; `wait` is the seconds until the next one may be sent."""

    def __init__(self, message: str, wait: int):
        super().__init__(message)
        self.wait = wait


@dataclass(frozen=True)
class TokenClaims:
    auth_user_id: str
    session_id: str
    mobile: str | None
    expires_at: int


def signing_keys(secret: str) -> list[bytes]:
    """AUTH_TOKEN_SECRET: one secret, or several joined by '|' while rotating (the first one signs). Each must be at
    least MIN_SECRET_LENGTH characters; shorter ones are ignored, so a weak setting turns WhatsApp sign-in off."""
    return [part.strip().encode() for part in (secret or "").split("|") if len(part.strip()) >= MIN_SECRET_LENGTH]


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def issue_access_token(secret: str, auth_user_id: str, session_id: str, mobile: str | None, now: int) -> tuple[str, int]:
    """(token, expires_at unix seconds)."""
    keys = signing_keys(secret)
    if not keys:
        raise TokenError("AUTH_TOKEN_SECRET is not set (at least 32 characters)")
    expires = now + ACCESS_SECONDS
    header = _b64(json.dumps({"alg": "HS256", "typ": "JWT"}, separators=(",", ":")).encode())
    claims = {"iss": ISSUER, "aud": AUDIENCE, "sub": auth_user_id, "sid": session_id, "mob": mobile, "iat": now, "exp": expires}
    body = _b64(json.dumps(claims, separators=(",", ":")).encode())
    signature = _b64(hmac.new(keys[0], f"{header}.{body}".encode(), hashlib.sha256).digest())
    return f"{header}.{body}.{signature}", expires


def is_ours(token: str) -> bool:
    """Cheap routing check (no trust): the token claims to be issued by this server. Supabase tokens say otherwise."""
    try:
        return json.loads(_unb64(token.split(".")[1])).get("iss") == ISSUER
    except (IndexError, ValueError, AttributeError, TypeError):
        return False


def verify_access_token(secret: str, token: str, now: int) -> TokenClaims:
    """Checks the signature against every configured key, the algorithm, issuer, audience and expiry."""
    keys = signing_keys(secret)
    if not keys:
        raise TokenError("Sign-in is not configured")
    try:
        header_text, body_text, signature_text = token.split(".")
        header = json.loads(_unb64(header_text))
        signature = _unb64(signature_text)
    except (ValueError, TypeError) as exc:
        raise TokenError("Malformed token") from exc
    if header.get("alg") != "HS256":
        raise TokenError("Unexpected token algorithm")
    signed = f"{header_text}.{body_text}".encode()
    if not any(hmac.compare_digest(hmac.new(key, signed, hashlib.sha256).digest(), signature) for key in keys):
        raise TokenError("Bad token signature")
    try:
        claims = json.loads(_unb64(body_text))
    except ValueError as exc:
        raise TokenError("Malformed token") from exc
    if claims.get("iss") != ISSUER or claims.get("aud") != AUDIENCE:
        raise TokenError("Token is not for this API")
    if not isinstance(claims.get("exp"), int) or claims["exp"] <= now:
        raise TokenError("Token expired")
    if not claims.get("sub") or not claims.get("sid"):
        raise TokenError("Malformed token")
    return TokenClaims(str(claims["sub"]), str(claims["sid"]), claims.get("mob") or None, claims["exp"])


def new_refresh_token() -> str:
    return secrets.token_urlsafe(32)


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def new_code() -> str:
    return f"{secrets.randbelow(10 ** CODE_DIGITS):0{CODE_DIGITS}d}"


def code_hash(secret: str, code_id: str, mobile: str, code: str) -> str:
    """Bound to one code row and one mobile, so a leaked hash cannot be reused elsewhere."""
    keys = signing_keys(secret)
    if not keys:
        raise TokenError("Sign-in is not configured")
    return hmac.new(keys[0], f"code:{code_id}:{mobile}:{code}".encode(), hashlib.sha256).hexdigest()


def code_matches(secret: str, code_id: str, mobile: str, code: str, stored: str) -> bool:
    """Tries every configured key, so codes sent just before a secret rotation still work."""
    for key in signing_keys(secret):
        candidate = hmac.new(key, f"code:{code_id}:{mobile}:{code}".encode(), hashlib.sha256).hexdigest()
        if hmac.compare_digest(candidate, stored):
            return True
    return False


def check_send_limits(sent_at: list[datetime], now: datetime) -> None:
    """`sent_at`: when codes went to this mobile in the last 24 hours. Raises CodeLimitError when one more is too many."""
    recent = sorted(time for time in sent_at if time > now - timedelta(days=1))
    if recent and (wait := RESEND_SECONDS - int((now - recent[-1]).total_seconds())) > 0:
        raise CodeLimitError(f"Please wait {wait} seconds before asking for a new code.", wait)
    last_hour = [time for time in recent if time > now - timedelta(hours=1)]
    if len(last_hour) >= HOURLY_CODES:
        wait = int((last_hour[0] + timedelta(hours=1) - now).total_seconds()) + 1
        raise CodeLimitError("Too many codes for this number. Please try again later.", wait)
    if len(recent) >= DAILY_CODES:
        wait = int((recent[0] + timedelta(days=1) - now).total_seconds()) + 1
        raise CodeLimitError("Too many codes for this number today. Please try again tomorrow.", wait)


def placeholder_email(mobile: str) -> str:
    """The account email of a WhatsApp-only login (never delivered; unique per number)."""
    return f"wa91{mobile}@phone.rightconnect.app"
