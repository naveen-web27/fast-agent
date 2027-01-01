"""WhatsApp sign-in on RightConnect's own server: send and check codes, link a number to an account, and issue,
refresh and revoke sessions. Tables from migration 052; token and code rules in server_tokens.py."""
from __future__ import annotations

import hashlib
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from uuid import UUID

from sqlalchemy import delete, func, or_, select, text, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.features.auth import server_tokens as tokens
from app.features.auth import whatsapp
from app.features.auth.whatsapp_otp import whatsapp_to
from app.models.auth_login import AuthCode, AuthLogin, AuthSession
from app.models.user import User

IST = timezone(timedelta(hours=5, minutes=30))
CODE_KEEP_DAYS = 2


class SignInError(Exception):
    """Shown to the person signing in. `status` is the HTTP status; `wait` (seconds) is sent as Retry-After."""

    def __init__(self, message: str, status: int = 400, wait: int | None = None):
        super().__init__(message)
        self.status = status
        self.wait = wait


@dataclass(frozen=True)
class IssuedSession:
    access_token: str
    refresh_token: str
    expires_at: int
    auth_user_id: UUID
    mobile: str


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def _lock_key(text_value: str) -> int:
    """A stable signed 64-bit key for pg_advisory_xact_lock."""
    return int.from_bytes(hashlib.sha256(text_value.encode()).digest()[:8], "big", signed=True)


async def linked_mobile(session: AsyncSession, auth_user_id: UUID) -> str | None:
    return await session.scalar(select(AuthLogin.subject).where(AuthLogin.auth_user_id == auth_user_id,
                                                                AuthLogin.provider == "whatsapp"))


async def send_code(session: AsyncSession, settings: Settings, mobile: str, purpose: str,
                    auth_user_id: UUID | None = None) -> None:
    """Creates a code for `mobile` and sends it on WhatsApp. Earlier unused codes for the same number stop working."""
    if not settings.whatsapp_signin:
        raise SignInError("WhatsApp sign-in is not available right now. Please sign in with Google.", 503)
    to = whatsapp_to(mobile)
    if not to:
        raise SignInError("Enter your 10-digit WhatsApp number (starts with 6, 7, 8 or 9).", 422)
    if purpose == "verify":
        owner = await session.scalar(select(AuthLogin.auth_user_id).where(AuthLogin.provider == "whatsapp",
                                                                          AuthLogin.subject == mobile))
        if owner is not None and owner != auth_user_id:
            raise SignInError("This number already has its own account. Sign out and use \"Continue with WhatsApp\" "
                              "with it instead.", 409)
    now = now_utc()
    # One sender at a time per number, so two quick taps cannot pass the limits together.
    await session.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": _lock_key(f"auth-code:{mobile}")})
    sent = (await session.scalars(select(AuthCode.created_at).where(AuthCode.mobile == mobile,
                                                                    AuthCode.created_at > now - timedelta(days=1)))).all()
    try:
        tokens.check_send_limits(list(sent), now)
    except tokens.CodeLimitError as exc:
        raise SignInError(str(exc), 429, exc.wait) from exc
    today = datetime.combine(now.astimezone(IST).date(), datetime.min.time(), IST)
    total_today = await session.scalar(select(func.count()).select_from(AuthCode).where(AuthCode.created_at >= today)) or 0
    if total_today >= settings.whatsapp_daily_code_limit:
        raise SignInError("WhatsApp sign-in is busy right now. Please sign in with Google or try again later.", 503)
    await session.execute(update(AuthCode).where(AuthCode.mobile == mobile, AuthCode.used_at.is_(None)).values(used_at=now))
    code, code_id = tokens.new_code(), uuid.uuid4()
    row = AuthCode(id=code_id, mobile=mobile, purpose=purpose, auth_user_id=auth_user_id,
                   code_hash=tokens.code_hash(settings.auth_token_secret, str(code_id), mobile, code),
                   expires_at=now + timedelta(seconds=tokens.CODE_SECONDS), created_at=now)
    session.add(row)
    # Saved before sending, so a failed send still counts toward the limits (stops message-pumping).
    await session.commit()
    try:
        await whatsapp.send_otp(settings, to, code)
    except whatsapp.WhatsAppNotConfiguredError as exc:
        raise SignInError("WhatsApp sign-in is not available right now. Please sign in with Google.", 503) from exc
    except whatsapp.WhatsAppDeliveryError as exc:
        await session.execute(update(AuthCode).where(AuthCode.id == code_id).values(used_at=now_utc()))
        await session.commit()
        raise SignInError(str(exc), exc.status) from exc


async def _check_code(session: AsyncSession, settings: Settings, mobile: str, code: str, purpose: str,
                      auth_user_id: UUID | None) -> None:
    now = now_utc()
    query = select(AuthCode).where(AuthCode.mobile == mobile, AuthCode.purpose == purpose, AuthCode.used_at.is_(None),
                                   AuthCode.expires_at > now)
    if purpose == "verify":
        query = query.where(AuthCode.auth_user_id == auth_user_id)
    row = await session.scalar(query.order_by(AuthCode.created_at.desc()).limit(1).with_for_update())
    if row is None:
        await session.rollback()
        raise SignInError("That code has expired. Tap Send again for a new one.")
    row.tries += 1
    if tokens.code_matches(settings.auth_token_secret, str(row.id), mobile, code, row.code_hash):
        row.used_at = now
        return
    if row.tries >= tokens.CODE_MAX_TRIES:
        row.used_at = now
        await session.commit()
        raise SignInError("Too many wrong tries. Tap Send again for a new code.", 429)
    await session.commit()
    raise SignInError("That code is wrong. Check WhatsApp and try again.")


async def _blocked(session: AsyncSession, auth_user_id: UUID) -> bool:
    return await session.scalar(select(User.blocked_at).where(User.auth_user_id == auth_user_id, User.deleted_at.is_(None))) is not None


async def _issue(session: AsyncSession, settings: Settings, auth_user_id: UUID, mobile: str, user_agent: str) -> IssuedSession:
    now = now_utc()
    refresh = tokens.new_refresh_token()
    row = AuthSession(id=uuid.uuid4(), auth_user_id=auth_user_id, refresh_hash=tokens.token_hash(refresh),
                      user_agent=(user_agent or "")[:160], created_at=now, last_used_at=now,
                      expires_at=now + timedelta(days=tokens.SESSION_DAYS))
    session.add(row)
    access, expires = tokens.issue_access_token(settings.auth_token_secret, str(auth_user_id), str(row.id), mobile,
                                                int(now.timestamp()))
    return IssuedSession(access, refresh, expires, auth_user_id, mobile)


async def sign_in(session: AsyncSession, settings: Settings, mobile: str, code: str, user_agent: str = "",
                  suspended_message: str = "Account suspended") -> IssuedSession:
    """Checks the code and signs in to the account of this number (a new account the first time)."""
    await _check_code(session, settings, mobile, code, "login", None)
    login = await session.scalar(select(AuthLogin).where(AuthLogin.provider == "whatsapp", AuthLogin.subject == mobile)
                                 .with_for_update())
    if login is None:
        login = AuthLogin(provider="whatsapp", subject=mobile, auth_user_id=uuid.uuid4(), verified_at=now_utc())
        session.add(login)
        try:
            await session.flush()
        except IntegrityError:
            # Someone else signed in with this number at the same moment: use their row.
            await session.rollback()
            await _check_code_used(session, mobile)
            login = await session.scalar(select(AuthLogin).where(AuthLogin.provider == "whatsapp", AuthLogin.subject == mobile))
    if await _blocked(session, login.auth_user_id):
        await session.commit()
        raise SignInError(suspended_message, 403)
    login.last_login_at = now_utc()
    issued = await _issue(session, settings, login.auth_user_id, mobile, user_agent)
    await session.commit()
    return issued


async def _check_code_used(session: AsyncSession, mobile: str) -> None:
    """After a rollback the code's used_at was lost; mark the latest code used again so it cannot be replayed."""
    await session.execute(update(AuthCode).where(AuthCode.mobile == mobile, AuthCode.used_at.is_(None))
                          .values(used_at=now_utc()))


async def link_number(session: AsyncSession, settings: Settings, auth_user_id: UUID, mobile: str, code: str) -> str:
    """'Verify my WhatsApp' for a signed-in (Google) account: the number becomes this account's verified mobile."""
    await _check_code(session, settings, mobile, code, "verify", auth_user_id)
    owner = await session.scalar(select(AuthLogin.auth_user_id).where(AuthLogin.provider == "whatsapp",
                                                                      AuthLogin.subject == mobile))
    if owner is not None and owner != auth_user_id:
        await session.commit()
        raise SignInError("This number already has its own account. Sign out and use \"Continue with WhatsApp\" with it "
                          "instead.", 409)
    if owner is None:
        await session.execute(delete(AuthLogin).where(AuthLogin.auth_user_id == auth_user_id, AuthLogin.provider == "whatsapp"))
        session.add(AuthLogin(provider="whatsapp", subject=mobile, auth_user_id=auth_user_id, verified_at=now_utc()))
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise SignInError("This number was just linked to another account.", 409) from exc
    return mobile


async def refresh(session: AsyncSession, settings: Settings, refresh_token: str) -> IssuedSession:
    """Rotates the refresh token. A rotated token works for ROTATION_GRACE_SECONDS (two tabs); an older one is treated as
    stolen and ends the session."""
    now = now_utc()
    hashed = tokens.token_hash(refresh_token)
    row = await session.scalar(select(AuthSession).where(or_(AuthSession.refresh_hash == hashed,
                                                             AuthSession.previous_hash == hashed)).with_for_update())
    if row is None or row.revoked_at is not None or row.expires_at <= now:
        raise SignInError("Please sign in again.", 401)
    if row.refresh_hash != hashed:
        if not row.rotated_at or (now - row.rotated_at).total_seconds() > tokens.ROTATION_GRACE_SECONDS:
            row.revoked_at = now
            await session.commit()
            raise SignInError("Please sign in again.", 401)
    if await _blocked(session, row.auth_user_id):
        raise SignInError("Account suspended", 403)
    mobile = await linked_mobile(session, row.auth_user_id)
    if not mobile:
        row.revoked_at = now
        await session.commit()
        raise SignInError("Please sign in again.", 401)
    new_token = tokens.new_refresh_token()
    row.previous_hash, row.refresh_hash, row.rotated_at, row.last_used_at = row.refresh_hash, tokens.token_hash(new_token), now, now
    row.expires_at = now + timedelta(days=tokens.SESSION_DAYS)
    access, expires = tokens.issue_access_token(settings.auth_token_secret, str(row.auth_user_id), str(row.id), mobile,
                                                int(now.timestamp()))
    await session.commit()
    return IssuedSession(access, new_token, expires, row.auth_user_id, mobile)


async def sign_out(session: AsyncSession, refresh_token: str) -> None:
    hashed = tokens.token_hash(refresh_token)
    await session.execute(update(AuthSession).where(or_(AuthSession.refresh_hash == hashed, AuthSession.previous_hash == hashed),
                                                    AuthSession.revoked_at.is_(None)).values(revoked_at=now_utc()))
    await session.commit()


async def sign_out_everywhere(session: AsyncSession, auth_user_id: UUID) -> None:
    await session.execute(update(AuthSession).where(AuthSession.auth_user_id == auth_user_id, AuthSession.revoked_at.is_(None))
                          .values(revoked_at=now_utc()))
    await session.commit()


async def purge(session: AsyncSession) -> int:
    """Old codes and ended sessions (run by the hourly cleanup)."""
    now = now_utc()
    codes = await session.execute(delete(AuthCode).where(AuthCode.created_at < now - timedelta(days=CODE_KEEP_DAYS)))
    sessions = await session.execute(delete(AuthSession).where(or_(AuthSession.expires_at < now,
                                                                   AuthSession.revoked_at < now - timedelta(days=7))))
    await session.commit()
    return (codes.rowcount or 0) + (sessions.rowcount or 0)


async def forget_account(session: AsyncSession, auth_user_id: UUID) -> None:
    """Account deletion: remove its WhatsApp login and end every session."""
    await session.execute(delete(AuthLogin).where(AuthLogin.auth_user_id == auth_user_id))
    await session.execute(update(AuthSession).where(AuthSession.auth_user_id == auth_user_id, AuthSession.revoked_at.is_(None))
                          .values(revoked_at=now_utc()))
    await session.commit()
