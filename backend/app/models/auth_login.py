"""RightConnect's own sign-in: login methods, WhatsApp codes and device sessions (migration 052)."""
import uuid
from datetime import datetime, timezone

from sqlalchemy import CHAR, CheckConstraint, DateTime, Index, SmallInteger, String, UniqueConstraint, func, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class AuthLogin(Base):
    """How an account signs in: ('whatsapp', mobile) now, ('google', subject) later."""
    __tablename__ = "auth_logins"
    __table_args__ = (
        CheckConstraint("provider IN ('whatsapp', 'google')", name="auth_logins_provider_check"),
        UniqueConstraint("auth_user_id", "provider", name="auth_logins_user_provider_key"),
    )

    provider: Mapped[str] = mapped_column(String(16), primary_key=True)
    subject: Mapped[str] = mapped_column(String(254), primary_key=True)
    auth_user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    verified_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow, server_default=func.now())
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow, server_default=func.now())


class AuthCode(Base):
    """A WhatsApp code (hash only). purpose 'login' signs in; 'verify' links the number to auth_user_id."""
    __tablename__ = "auth_codes"
    __table_args__ = (
        CheckConstraint("mobile ~ '^[6-9][0-9]{9}$'", name="auth_codes_mobile_check"),
        CheckConstraint("purpose IN ('login', 'verify')", name="auth_codes_purpose_check"),
        Index("auth_codes_mobile_idx", "mobile", "created_at"),
        Index("auth_codes_created_idx", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    mobile: Mapped[str] = mapped_column(CHAR(10), nullable=False)
    purpose: Mapped[str] = mapped_column(String(8), nullable=False)
    auth_user_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    code_hash: Mapped[str] = mapped_column(CHAR(64), nullable=False)
    tries: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=0, server_default=text("0"))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow, server_default=func.now())


class AuthSession(Base):
    """One signed-in device. Only hashes of refresh tokens are stored; the previous one works briefly after rotation."""
    __tablename__ = "auth_sessions"
    __table_args__ = (Index("auth_sessions_user_idx", "auth_user_id"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    auth_user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    refresh_hash: Mapped[str] = mapped_column(CHAR(64), nullable=False, unique=True)
    previous_hash: Mapped[str | None] = mapped_column(CHAR(64))
    rotated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    user_agent: Mapped[str] = mapped_column(String(160), nullable=False, default="", server_default=text("''"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow, server_default=func.now())
    last_used_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow, server_default=func.now())
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
