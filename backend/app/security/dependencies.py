"""Access-token verification for protected API routes.

Two kinds of token are accepted:
* RightConnect's own (WhatsApp sign-in, server_tokens.py): checked locally, plus whether the device session is still
  active (cached for TOKEN_CACHE_SECONDS).
* Supabase's (Google sign-in, until it moves here too): checked with Supabase's /auth/v1/user.
Either way the WhatsApp-verified mobile comes from our own `auth_logins` table, and blocked accounts get 403.
"""
import hashlib
import time
from dataclasses import dataclass
from uuid import UUID

import httpx
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import literal, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.features.auth import server_tokens
from app.models.auth_login import AuthLogin, AuthSession
from app.models.user import User

bearer_scheme = HTTPBearer(auto_error=False)

SUSPENDED_DETAIL = "Your account has been suspended. Please contact support at rightconnect.co@gmail.com."
INVALID_DETAIL = "Invalid or expired access token"

# Verified tokens are trusted for a short while so each API call doesn't wait on the database or Supabase.
TOKEN_CACHE_SECONDS = 60
TOKEN_CACHE_MAX = 5000
_http_client: httpx.AsyncClient | None = None


@dataclass(frozen=True)
class AuthIdentity:
    """A signed-in person. `mobile`: their WhatsApp-verified Indian mobile (10 digits) or None. `source`: 'server' for
    RightConnect's own WhatsApp sessions, 'supabase' for Google sign-in."""
    auth_user_id: UUID
    mobile: str | None = None
    source: str = "supabase"


_token_cache: dict[str, tuple[AuthIdentity, float]] = {}


def forget_user(auth_user_id: UUID) -> None:
    """Drop cached identities of one account (after linking a number or signing out everywhere)."""
    for key in [key for key, (identity, _) in _token_cache.items() if identity.auth_user_id == auth_user_id]:
        _token_cache.pop(key, None)


async def _supabase_user_id(settings: Settings, token: str) -> UUID:
    global _http_client
    if not settings.supabase_url or not settings.supabase_publishable_key:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=INVALID_DETAIL)
    if _http_client is None:
        _http_client = httpx.AsyncClient(timeout=10)
    response = await _http_client.get(
        f"{settings.supabase_url.rstrip('/')}/auth/v1/user",
        headers={"apikey": settings.supabase_publishable_key, "Authorization": f"Bearer {token}"},
    )
    if response.status_code != status.HTTP_200_OK:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=INVALID_DETAIL)
    try:
        return UUID(response.json()["id"])
    except (KeyError, ValueError, TypeError) as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid auth user response") from exc


async def get_auth_identity(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    settings: Settings = Depends(get_settings),
    session: AsyncSession = Depends(get_db),
) -> AuthIdentity:
    """Validate an access token: the auth user ID, verified mobile and where it came from; blocked accounts get 403."""
    if credentials is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Bearer token required")
    token = credentials.credentials
    cache_key = hashlib.sha256(token.encode()).hexdigest()
    now = time.monotonic()
    cached = _token_cache.get(cache_key)
    if cached is not None and cached[1] > now:
        # Already passed the checks below; a block or sign-out takes effect within TOKEN_CACHE_SECONDS.
        return cached[0]

    session_id = None
    if server_tokens.is_ours(token):
        try:
            claims = server_tokens.verify_access_token(settings.auth_token_secret, token, int(time.time()))
            user_id, session_id = UUID(claims.auth_user_id), UUID(claims.session_id)
        except (server_tokens.TokenError, ValueError) as exc:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=INVALID_DETAIL) from exc
        source = "server"
    else:
        user_id, source = await _supabase_user_id(settings, token), "supabase"

    blocked = select(User.blocked_at).where(User.auth_user_id == user_id, User.deleted_at.is_(None)).limit(1).scalar_subquery()
    mobile = select(AuthLogin.subject).where(AuthLogin.auth_user_id == user_id, AuthLogin.provider == "whatsapp").scalar_subquery()
    active = (select(AuthSession.id).where(AuthSession.id == session_id, AuthSession.auth_user_id == user_id,
                                           AuthSession.revoked_at.is_(None)).scalar_subquery()
              if session_id else literal(None))
    blocked_at, linked, session_ok = (await session.execute(select(blocked, mobile, active))).one()
    if source == "server" and session_ok is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=INVALID_DETAIL)
    if blocked_at is not None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=SUSPENDED_DETAIL)
    identity = AuthIdentity(user_id, linked, source)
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
    """Validate an access token and return its verified auth user ID; blocked accounts get 403."""
    return identity.auth_user_id
