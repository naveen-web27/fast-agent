"""Supabase access-token verification for protected API routes."""
import hashlib
import time
from dataclasses import dataclass
from uuid import UUID

import httpx
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.features.auth.whatsapp_otp import indian_mobile
from app.models.user import User

bearer_scheme = HTTPBearer(auto_error=False)

SUSPENDED_DETAIL = "Your account has been suspended. Please contact support at rightconnect.co@gmail.com."

# Verified tokens are trusted for a short while so each API call doesn't wait on Supabase.
TOKEN_CACHE_SECONDS = 60
TOKEN_CACHE_MAX = 5000
_http_client: httpx.AsyncClient | None = None


@dataclass(frozen=True)
class AuthIdentity:
    """A verified Supabase user. `mobile` is their WhatsApp-verified Indian mobile (10 digits) or None: set by
    "Continue with WhatsApp" or "Verify my WhatsApp" (Supabase confirms the number with a code)."""
    auth_user_id: UUID
    mobile: str | None = None


_token_cache: dict[str, tuple[AuthIdentity, float]] = {}


def identity_from_user(data: dict) -> AuthIdentity:
    """AuthIdentity from Supabase's /auth/v1/user answer; the phone counts only once Supabase confirmed it."""
    mobile = indian_mobile(data.get("phone")) if data.get("phone") and data.get("phone_confirmed_at") else None
    return AuthIdentity(UUID(data["id"]), mobile)


async def _verify_with_supabase(settings: Settings, token: str) -> AuthIdentity:
    global _http_client
    if _http_client is None:
        _http_client = httpx.AsyncClient(timeout=10)
    response = await _http_client.get(
        f"{settings.supabase_url.rstrip('/')}/auth/v1/user",
        headers={"apikey": settings.supabase_publishable_key, "Authorization": f"Bearer {token}"},
    )
    if response.status_code != status.HTTP_200_OK:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired access token")
    try:
        return identity_from_user(response.json())
    except (KeyError, ValueError, TypeError) as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid auth user response") from exc


async def get_auth_identity(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    settings: Settings = Depends(get_settings),
    session: AsyncSession = Depends(get_db),
) -> AuthIdentity:
    """Validate a Supabase access token: the auth user ID and verified mobile; blocked accounts get 403."""
    if not settings.supabase_url or not settings.supabase_publishable_key:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Supabase authentication is not configured",
        )
    if credentials is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Bearer token required")

    cache_key = hashlib.sha256(credentials.credentials.encode()).hexdigest()
    now = time.monotonic()
    cached = _token_cache.get(cache_key)
    if cached is not None and cached[1] > now:
        # Already passed the blocked check below; a new block takes effect within TOKEN_CACHE_SECONDS.
        return cached[0]

    identity = await _verify_with_supabase(settings, credentials.credentials)
    blocked_at = await session.scalar(
        select(User.blocked_at).where(User.auth_user_id == identity.auth_user_id, User.deleted_at.is_(None))
    )
    if blocked_at is not None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=SUSPENDED_DETAIL)
    if len(_token_cache) >= TOKEN_CACHE_MAX:
        _token_cache.clear()
    _token_cache[cache_key] = (identity, now + TOKEN_CACHE_SECONDS)
    return identity


async def get_optional_identity(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    settings: Settings = Depends(get_settings),
    session: AsyncSession = Depends(get_db),
) -> AuthIdentity | None:
    """The caller on endpoints that also work without login: None without a token (a bad token is still 401)."""
    if credentials is None:
        return None
    return await get_auth_identity(credentials, settings, session)


async def get_current_auth_user_id(identity: AuthIdentity = Depends(get_auth_identity)) -> UUID:
    """Validate a Supabase access token and return its verified auth user ID; blocked accounts get 403."""
    return identity.auth_user_id