"""ORM models for the Thirumana Thagaval Maiyam (marriage bureau): bride/groom profiles, their photos and proposals."""
import uuid
from datetime import date, datetime, time

from sqlalchemy import (Boolean, Date, DateTime, Float, ForeignKey, Identity, Integer, LargeBinary, SmallInteger, String, Text,
                        Time, func, text)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class MatrimonyProfile(Base):
    __tablename__ = "matrimony_profiles"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    # Shown to brokers and families as the profile code, e.g. TM1001.
    profile_no: Mapped[int] = mapped_column(Integer, Identity(start=1001), unique=True)
    gender: Mapped[str] = mapped_column(String, nullable=False)  # bride | groom
    status: Mapped[str] = mapped_column(String, nullable=False, default="pending")
    source: Mapped[str] = mapped_column(String, nullable=False, default="admin")  # admin | web_form
    full_name: Mapped[str] = mapped_column(String, nullable=False)
    date_of_birth: Mapped[date] = mapped_column(Date, nullable=False)
    birth_time: Mapped[time | None] = mapped_column(Time)
    birth_place: Mapped[str | None] = mapped_column(String)
    birth_latitude: Mapped[float | None] = mapped_column(Float)
    birth_longitude: Mapped[float | None] = mapped_column(Float)
    birth_timezone: Mapped[str | None] = mapped_column(String)
    # Zero-based indices (same as the porutham API). Family-entered values win over computed ones.
    rasi: Mapped[int | None] = mapped_column(SmallInteger)
    nakshatra: Mapped[int | None] = mapped_column(SmallInteger)
    pada: Mapped[int | None] = mapped_column(SmallInteger)
    lagnam: Mapped[int | None] = mapped_column(SmallInteger)
    horoscope_source: Mapped[str | None] = mapped_column(String)  # family | computed
    horoscope_mismatch: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    chevvai_dosham: Mapped[str] = mapped_column(String, nullable=False, default="unknown")  # yes | no | unknown
    rahu_ketu_dosham: Mapped[str] = mapped_column(String, nullable=False, default="unknown")
    # family (entered) | computed (calculated from birth details: only a pointer to confirm with an astrologer) | None
    chevvai_source: Mapped[str | None] = mapped_column(String)
    rahu_ketu_source: Mapped[str | None] = mapped_column(String)
    height_cm: Mapped[int | None] = mapped_column(SmallInteger)
    marital_status: Mapped[str] = mapped_column(String, nullable=False, default="never_married")
    religion: Mapped[str | None] = mapped_column(String)
    caste: Mapped[str | None] = mapped_column(String)
    sub_caste: Mapped[str | None] = mapped_column(String)
    gothram: Mapped[str | None] = mapped_column(String)
    kula_deivam: Mapped[str | None] = mapped_column(String)
    mother_tongue: Mapped[str | None] = mapped_column(String)
    education: Mapped[str | None] = mapped_column(String)
    occupation: Mapped[str | None] = mapped_column(String)
    employment_type: Mapped[str | None] = mapped_column(String)
    monthly_income: Mapped[int | None] = mapped_column(Integer)
    work_location: Mapped[str | None] = mapped_column(String)
    native_place: Mapped[str | None] = mapped_column(String)
    city: Mapped[str | None] = mapped_column(String)
    district: Mapped[str | None] = mapped_column(String)
    state: Mapped[str | None] = mapped_column(String)
    country: Mapped[str | None] = mapped_column(String)
    father_name: Mapped[str | None] = mapped_column(String)
    father_occupation: Mapped[str | None] = mapped_column(String)
    mother_name: Mapped[str | None] = mapped_column(String)
    mother_occupation: Mapped[str | None] = mapped_column(String)
    siblings: Mapped[str | None] = mapped_column(Text)
    family_type: Mapped[str | None] = mapped_column(String)
    assets: Mapped[str | None] = mapped_column(Text)
    contact_name: Mapped[str | None] = mapped_column(String)
    contact_relation: Mapped[str | None] = mapped_column(String)
    phone: Mapped[str] = mapped_column(String, nullable=False)
    whatsapp: Mapped[str | None] = mapped_column(String)
    email: Mapped[str | None] = mapped_column(String)
    about: Mapped[str | None] = mapped_column(Text)
    expectations: Mapped[str | None] = mapped_column(Text)
    pref_age_min: Mapped[int | None] = mapped_column(SmallInteger)
    pref_age_max: Mapped[int | None] = mapped_column(SmallInteger)
    pref_castes: Mapped[str | None] = mapped_column(String)
    pref_locations: Mapped[str | None] = mapped_column(String)
    admin_notes: Mapped[str | None] = mapped_column(Text)
    registration_fee: Mapped[int | None] = mapped_column(Integer)
    fee_paid: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    # Pre-marriage medical check. Results map a test key (hiv, hbsag, ...) to normal | abnormal; a missing key means not done.
    medical_check_pref: Mapped[str | None] = mapped_column(String)  # required | preferred | not_needed
    blood_group: Mapped[str | None] = mapped_column(String)
    medical_tested_on: Mapped[date | None] = mapped_column(Date)
    medical_lab: Mapped[str | None] = mapped_column(String)
    medical_results: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb"))
    # Declared long-term illness or medication; bureau only.
    medical_notes: Mapped[str | None] = mapped_column(Text)
    # Lets a family attach photos right after submitting the public form, without an account.
    upload_token_hash: Mapped[str | None] = mapped_column(String)
    upload_token_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    consent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class MatrimonyPhoto(Base):
    __tablename__ = "matrimony_photos"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    profile_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("matrimony_profiles.id", ondelete="CASCADE"), nullable=False
    )
    kind: Mapped[str] = mapped_column(String, nullable=False, default="photo")  # photo | horoscope
    content_type: Mapped[str] = mapped_column(String, nullable=False)
    data: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    thumb: Mapped[bytes | None] = mapped_column(LargeBinary)
    position: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class MatrimonyProposal(Base):
    __tablename__ = "matrimony_proposals"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    bride_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("matrimony_profiles.id", ondelete="CASCADE"), nullable=False
    )
    groom_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("matrimony_profiles.id", ondelete="CASCADE"), nullable=False
    )
    stage: Mapped[str] = mapped_column(String, nullable=False, default="suggested")
    score: Mapped[int | None] = mapped_column(SmallInteger)
    note: Mapped[str | None] = mapped_column(Text)
    created_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class MatrimonyShare(Base):
    """A customer shortlist link created by a broker for one anchor profile."""
    __tablename__ = "matrimony_shares"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    anchor_profile_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("matrimony_profiles.id", ondelete="CASCADE"), nullable=False
    )
    token_hash: Mapped[str] = mapped_column(String, nullable=False, unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    view_limit: Mapped[int | None] = mapped_column(Integer)
    view_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_viewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class MatrimonyShareItem(Base):
    """One profile inside a shortlist link."""
    __tablename__ = "matrimony_share_items"

    share_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("matrimony_shares.id", ondelete="CASCADE"), primary_key=True
    )
    profile_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("matrimony_profiles.id", ondelete="CASCADE"), primary_key=True
    )
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    # Random code in the per-profile link (?p=...), so the link never shows the TM number or IDs.
    ref: Mapped[str] = mapped_column(String, nullable=False, unique=True)


class MatrimonyDocument(Base):
    """Medical report files. Broker-only: never served on customer links."""
    __tablename__ = "matrimony_documents"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    profile_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("matrimony_profiles.id", ondelete="CASCADE"), nullable=False
    )
    kind: Mapped[str] = mapped_column(String, nullable=False, default="medical_report")
    file_name: Mapped[str] = mapped_column(String, nullable=False)
    content_type: Mapped[str] = mapped_column(String, nullable=False)
    data: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    created_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
