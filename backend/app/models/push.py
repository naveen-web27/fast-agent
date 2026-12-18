"""RightOffers app notifications: one row per India date once the daily summary was sent (migration 046)."""
from datetime import date, datetime, timezone

from sqlalchemy import Date, DateTime, Integer, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class PushDigestRun(Base):
    __tablename__ = "push_digest_runs"

    run_date: Mapped[date] = mapped_column(Date, primary_key=True)
    districts: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    offers: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow, server_default=func.now())
