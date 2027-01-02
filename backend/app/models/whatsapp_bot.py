"""RightOffers WhatsApp chatbot: contacts (area + offer-message consent), handled message ids (migration 054) and weekly
offer-message campaigns (migration 055)."""
import uuid
from datetime import datetime, timezone

from sqlalchemy import CHAR, CheckConstraint, DateTime, Index, Integer, String, func, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class WhatsAppContact(Base):
    __tablename__ = "whatsapp_contacts"
    __table_args__ = (
        CheckConstraint("mobile ~ '^[6-9][0-9]{9}$'", name="whatsapp_contacts_mobile_check"),
        CheckConstraint("pincode IS NULL OR pincode ~ '^[1-9][0-9]{5}$'", name="whatsapp_contacts_pincode_check"),
        Index("whatsapp_contacts_optin_idx", "pincode", postgresql_where=text("opted_in_at IS NOT NULL AND opted_out_at IS NULL")),
    )

    mobile: Mapped[str] = mapped_column(CHAR(10), primary_key=True)
    pincode: Mapped[str | None] = mapped_column(CHAR(6))
    opted_in_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    opted_out_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Last weekly offer message (migration 055): at most one every 6 days.
    last_marketing_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_message_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow, server_default=func.now())
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow, server_default=func.now())


class WhatsAppInbound(Base):
    __tablename__ = "whatsapp_inbound"
    __table_args__ = (Index("whatsapp_inbound_received_idx", "received_at"),)

    message_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow, server_default=func.now())


class MarketingCampaign(Base):
    """One send from the admin "📣 Marketing" screen (migration 055). area = postal district (3 digits), None = all."""
    __tablename__ = "marketing_campaigns"
    __table_args__ = (
        CheckConstraint("area IS NULL OR area ~ '^[1-9][0-9]{2}$'", name="marketing_campaigns_area_check"),
        CheckConstraint("status IN ('sending', 'done', 'failed')", name="marketing_campaigns_status_check"),
        Index("marketing_campaigns_created_idx", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    area: Mapped[str | None] = mapped_column(String(3))
    template: Mapped[str] = mapped_column(String(512), nullable=False)
    status: Mapped[str] = mapped_column(String(8), nullable=False, default="sending", server_default=text("'sending'"))
    audience: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    sent: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    skipped: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    failed: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    created_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow, server_default=func.now())
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
