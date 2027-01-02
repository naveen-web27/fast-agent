"""Namma Ooru Offers: local shops, paid poster packs, offer posters, votes, reports and menu cards (migration 038)."""
import uuid
from datetime import date, datetime, time, timezone
from decimal import Decimal

from sqlalchemy import (CHAR, Boolean, CheckConstraint, Date, DateTime, ForeignKey, Index, Integer, LargeBinary, Numeric, SmallInteger, String, Time,
                        UniqueConstraint, func, text)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class OfferShop(Base):
    __tablename__ = "offer_shops"
    __table_args__ = (
        CheckConstraint("status IN ('active', 'hidden')"),
        CheckConstraint("owner_auth_id IS NOT NULL OR owner_email IS NOT NULL", name="offer_shops_owner_check"),
        CheckConstraint("pincode ~ '^[1-9][0-9]{5}$'"),
        CheckConstraint("loyalty_mode IS NULL OR loyalty_mode IN ('visits', 'spend')", name="offer_shops_loyalty_mode_check"),
        Index("offer_shops_owner_idx", "owner_auth_id"),
        Index("offer_shops_pincode_idx", "pincode"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    # Supabase auth id: Google sign-in is enough, marketplace onboarding is not required. NULL until an admin-added
    # shop is claimed by signing in with owner_email.
    owner_auth_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    owner_email: Mapped[str | None] = mapped_column(String(254))
    slug: Mapped[str] = mapped_column(String(16), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    category: Mapped[str] = mapped_column(String(24), nullable=False)
    about: Mapped[str] = mapped_column(String(300), nullable=False, default="", server_default="")
    phone: Mapped[str] = mapped_column(String(10), nullable=False)
    whatsapp: Mapped[str | None] = mapped_column(String(10))
    address: Mapped[str] = mapped_column(String(200), nullable=False)
    area: Mapped[str] = mapped_column(String(100), nullable=False, default="", server_default="")
    district: Mapped[str] = mapped_column(String(100), nullable=False, default="", server_default="")
    pincode: Mapped[str] = mapped_column(CHAR(6), nullable=False)
    maps_url: Mapped[str | None] = mapped_column(String(500))
    order_url: Mapped[str | None] = mapped_column(String(500))
    # Optional RightConnect expert/company profile whose video showcases appear on the shop page.
    profile_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("profiles.id", ondelete="SET NULL"))
    status: Mapped[str] = mapped_column(String(8), nullable=False, default="active", server_default="active")
    admin_note: Mapped[str | None] = mapped_column(String(300))
    view_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    call_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    whatsapp_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    maps_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    share_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    # Table QR (migration 043).
    scan_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    google_review_url: Mapped[str | None] = mapped_column(String(500))
    reviews_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # WhatsApp orders (migration 047): the shop page's order sheet. Orders go to WhatsApp and are only counted.
    takes_orders: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default=text("true"))
    home_delivery: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=text("false"))
    table_booking: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=text("false"))
    order_note: Mapped[str] = mapped_column(String(120), nullable=False, default="", server_default="")
    order_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    # Loyalty card (migration 047): 'visits' or 'spend' (None = off) and 1-3 rewards [{"need": 1000, "reward": "Dessert"}].
    loyalty_mode: Mapped[str | None] = mapped_column(String(6))
    loyalty_tiers: Mapped[list] = mapped_column(JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb"))
    # Set while phone or whatsapp is the owner's WhatsApp-verified mobile (migration 050): "Verified shop" badge.
    phone_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Public star rating (migration 053): owner opt-in; shown with 3+ reviews. Kept up to date from offer_reviews.
    show_rating: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=text("false"))
    rating_avg: Mapped[Decimal | None] = mapped_column(Numeric(2, 1))
    rating_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow, server_default=func.now())


class OfferPack(Base):
    """A purchase: 'posters' gives poster slots for some days; 'boost' lifts one offer to the top for some days;
    'qr' turns on table-QR reviews for some days (migration 043; source 'free' = the 30-day trial)."""
    __tablename__ = "offer_packs"
    __table_args__ = (
        CheckConstraint("kind IN ('posters', 'boost', 'qr')", name="offer_packs_kind_check"),
        CheckConstraint("status IN ('pending', 'paid')"),
        CheckConstraint("amount_paise >= 0 AND (amount_paise >= 100 OR source IN ('admin', 'free'))", name="offer_packs_amount_check"),
        CheckConstraint("source IN ('razorpay', 'admin', 'free')", name="offer_packs_source_check"),
        CheckConstraint("video_slots >= 0", name="offer_packs_video_slots_check"),
        CheckConstraint("slots >= 0 AND days > 0"),
        Index("offer_packs_shop_idx", "shop_id", "status", "expires_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    shop_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("offer_shops.id", ondelete="CASCADE"), nullable=False)
    owner_auth_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    # 'razorpay' = paid online; 'admin' = given by an admin who collected the fee offline (amount may be 0);
    # 'free' = one of the first free offers (migration 042).
    source: Mapped[str] = mapped_column(String(8), nullable=False, default="razorpay", server_default="razorpay")
    # Shop phone a free pack was counted against, so editing the phone does not reset the free count.
    free_phone: Mapped[str | None] = mapped_column(String(10))
    note: Mapped[str | None] = mapped_column(String(200))
    granted_by_auth_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    video_slots: Mapped[int] = mapped_column(Integer, nullable=False, default=3, server_default=text("3"))
    kind: Mapped[str] = mapped_column(String(8), nullable=False, default="posters", server_default="posters")
    # Boost packs only; plain column (no FK) so deleting an offer never touches payment records.
    offer_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    amount_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    slots: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    days: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(8), nullable=False, default="pending", server_default="pending")
    razorpay_order_id: Mapped[str | None] = mapped_column(String(64), unique=True)
    razorpay_payment_id: Mapped[str | None] = mapped_column(String(64), unique=True)
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow, server_default=func.now())


class Offer(Base):
    __tablename__ = "offers"
    __table_args__ = (
        CheckConstraint("status IN ('active', 'hidden')"),
        CheckConstraint("auto_check IN ('clean', 'skipped', 'error')"),
        CheckConstraint("ends_at > starts_at"),
        CheckConstraint("(open_time IS NULL AND close_time IS NULL) OR (open_time IS NOT NULL AND close_time IS NOT NULL AND close_time > open_time)",
                        name="offers_daily_hours_check"),
        CheckConstraint("today_status IS NULL OR today_status IN ('out_of_stock', 'crowded', 'ending_soon', 'starts_at')",
                        name="offers_today_status_check"),
        Index("offers_live_idx", "status", "ends_at"),
        Index("offers_shop_idx", "shop_id", "ends_at"),
        Index("offers_pack_idx", "pack_id"),
        CheckConstraint("cardinality(tags) <= 8", name="offers_tags_check"),
        Index("offers_tags_idx", "tags", postgresql_using="gin"),
        CheckConstraint("deal_type IS NULL OR deal_type IN ('bogo', 'b2g1', 'buy_get', 'percent', 'flat', 'combo', 'free_gift', "
                        "'special_price')", name="offers_deal_type_check"),
        CheckConstraint("deal_source IS NULL OR deal_source IN ('owner', 'auto')", name="offers_deal_source_check"),
        CheckConstraint("discount_pct IS NULL OR discount_pct BETWEEN 1 AND 95", name="offers_discount_pct_check"),
        Index("offers_deal_idx", "deal_type", postgresql_where=text("deal_type IS NOT NULL")),
        CheckConstraint("redeem_limit IS NULL OR redeem_limit BETWEEN 1 AND 10000", name="offers_redeem_limit_check"),
        CheckConstraint("redeem_mode IN ('visit', 'whatsapp')", name="offers_redeem_mode_check"),
        CheckConstraint("redeem_count >= 0", name="offers_redeem_count_check"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    slug: Mapped[str] = mapped_column(String(16), nullable=False, unique=True)
    shop_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("offer_shops.id", ondelete="CASCADE"), nullable=False)
    pack_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("offer_packs.id", ondelete="CASCADE"), nullable=False)
    title: Mapped[str] = mapped_column(String(80), nullable=False)
    details: Mapped[str] = mapped_column(String(400), nullable=False, default="", server_default="")
    discount_label: Mapped[str] = mapped_column(String(24), nullable=False, default="", server_default="")
    coupon_code: Mapped[str | None] = mapped_column(String(24))
    order_url: Mapped[str | None] = mapped_column(String(500))
    video_url: Mapped[str | None] = mapped_column(String(500))
    festival: Mapped[str | None] = mapped_column(String(20))
    # Owner-picked product types, lowercase (migration 048); the feed's product chips match them exactly.
    tags: Mapped[list[str]] = mapped_column(ARRAY(String(24)), nullable=False, default=list, server_default=text("'{}'"))
    # "First N customers" (migration 049): None = off. redeem_count = offer_redemptions rows, kept here for the feed.
    redeem_limit: Mapped[int | None] = mapped_column(Integer)
    redeem_mode: Mapped[str] = mapped_column(String(8), nullable=False, default="visit", server_default="visit")
    redeem_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    # Deal type (migration 053): owner-picked ('owner') or detected from the text ('auto'); None source = not classified yet.
    deal_type: Mapped[str | None] = mapped_column(String(13))
    deal_source: Mapped[str | None] = mapped_column(String(5))
    discount_pct: Mapped[int | None] = mapped_column(SmallInteger)
    poster: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    poster_type: Mapped[str] = mapped_column(String(12), nullable=False)
    thumb: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow, server_default=func.now())
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    boosted_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Daily hours in India time; both NULL = live all day.
    open_time: Mapped[time | None] = mapped_column(Time)
    close_time: Mapped[time | None] = mapped_column(Time)
    # Owner's status for one India date (out_of_stock / crowded / ending_soon / starts_at); ignored on other days.
    today_status: Mapped[str | None] = mapped_column(String(12))
    today_status_date: Mapped[date | None] = mapped_column(Date)
    today_starts_at: Mapped[time | None] = mapped_column(Time)
    # Set while turned off by the owner/admin: hidden from visitors, slot kept, end date keeps running (migration 041).
    paused_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(8), nullable=False, default="active", server_default="active")
    hidden_reason: Mapped[str | None] = mapped_column(String(200))
    auto_check: Mapped[str] = mapped_column(String(8), nullable=False, default="skipped", server_default="skipped")
    like_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    dislike_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    report_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    view_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    share_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    click_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow, server_default=func.now())


class OfferRedemption(Base):
    """A customer who got a "first N customers" offer, recorded by the owner (migration 049). One per mobile per offer;
    deleted with the offer (ended offers are deleted after ENDED_KEEP_DAYS) or when it is posted again."""
    __tablename__ = "offer_redemptions"
    __table_args__ = (
        CheckConstraint("mobile ~ '^[6-9][0-9]{9}$'", name="offer_redemptions_mobile_check"),
        CheckConstraint("code IS NULL OR code ~ '^[0-9]{6}$'", name="offer_redemptions_code_check"),
        CheckConstraint("code IS NOT NULL OR confirmed_at IS NOT NULL", name="offer_redemptions_confirmed_check"),
        UniqueConstraint("offer_id", "mobile", name="offer_redemptions_mobile_key"),
        Index("offer_redemptions_offer_idx", "offer_id", "created_at"),
        Index("offer_redemptions_code_key", "offer_id", "code", unique=True, postgresql_where=text("code IS NOT NULL")),
        Index("offer_redemptions_user_key", "offer_id", "auth_user_id", unique=True,
              postgresql_where=text("auth_user_id IS NOT NULL")),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    offer_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("offers.id", ondelete="CASCADE"), nullable=False)
    mobile: Mapped[str] = mapped_column(CHAR(10), nullable=False)
    email: Mapped[str | None] = mapped_column(String(254))
    created_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow, server_default=func.now())
    # Claim codes (migration 050): the customer's account and 6-digit code; confirmed_at NULL = not used yet (not counted).
    auth_user_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    code: Mapped[str | None] = mapped_column(CHAR(6))
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class OfferVote(Base):
    """One like (1) or dislike (-1) per signed-in person per offer. Dislikes are shown only to admins."""
    __tablename__ = "offer_votes"
    __table_args__ = (
        CheckConstraint("value IN (-1, 1)"),
        Index("offer_votes_recent_idx", "offer_id", "voted_at"),
    )

    offer_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("offers.id", ondelete="CASCADE"), primary_key=True)
    auth_user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    value: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    voted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow, server_default=func.now())


class OfferReport(Base):
    __tablename__ = "offer_reports"
    __table_args__ = (
        UniqueConstraint("offer_id", "auth_user_id"),
        CheckConstraint("reason IN ('adult', 'abusive', 'fake', 'wrong_info', 'other')"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    offer_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("offers.id", ondelete="CASCADE"), nullable=False)
    auth_user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    reason: Mapped[str] = mapped_column(String(12), nullable=False)
    note: Mapped[str] = mapped_column(String(300), nullable=False, default="", server_default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow, server_default=func.now())


class OfferMenuPage(Base):
    """Menu card / price list: images (≤300 KB each) or one PDF (≤2 MB). Free after the shop's first paid pack."""
    __tablename__ = "offer_menu_pages"
    __table_args__ = (
        CheckConstraint("kind IN ('image', 'pdf')"),
        Index("offer_menu_pages_shop_idx", "shop_id", "position"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    shop_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("offer_shops.id", ondelete="CASCADE"), nullable=False)
    kind: Mapped[str] = mapped_column(String(8), nullable=False)
    content_type: Mapped[str] = mapped_column(String(32), nullable=False)
    data: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    position: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=0, server_default=text("0"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow, server_default=func.now())


class OfferMember(Base):
    """Visitors who signed in to like offers; the mobile number is optional."""
    __tablename__ = "offer_members"
    __table_args__ = (CheckConstraint("phone IS NULL OR phone ~ '^[6-9][0-9]{9}$'"),)

    auth_user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    phone: Mapped[str | None] = mapped_column(String(10))
    pincode: Mapped[str | None] = mapped_column(CHAR(6))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow, server_default=func.now())


class OfferVideo(Base):
    """Owner offer video: a YouTube Shorts / Instagram Reel link with a cover. Uses a pack's video slots and expires."""
    __tablename__ = "offer_videos"
    __table_args__ = (
        CheckConstraint("platform IN ('youtube', 'instagram')"),
        CheckConstraint("status IN ('active', 'hidden')"),
        CheckConstraint("ends_at > starts_at"),
        CheckConstraint("cover IS NOT NULL OR cover_url IS NOT NULL"),
        Index("offer_videos_live_idx", "status", "ends_at"),
        Index("offer_videos_shop_idx", "shop_id", "ends_at"),
        Index("offer_videos_pack_idx", "pack_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    shop_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("offer_shops.id", ondelete="CASCADE"), nullable=False)
    pack_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("offer_packs.id", ondelete="CASCADE"), nullable=False)
    source_url: Mapped[str] = mapped_column(String(500), nullable=False)
    platform: Mapped[str] = mapped_column(String(10), nullable=False)
    title: Mapped[str] = mapped_column(String(80), nullable=False)
    description: Mapped[str] = mapped_column(String(300), nullable=False, default="", server_default="")
    # Uploaded cover (required for Instagram) or the YouTube thumbnail URL.
    cover: Mapped[bytes | None] = mapped_column(LargeBinary)
    cover_url: Mapped[str | None] = mapped_column(String(300))
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow, server_default=func.now())
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    status: Mapped[str] = mapped_column(String(8), nullable=False, default="active", server_default="active")
    hidden_reason: Mapped[str | None] = mapped_column(String(200))
    play_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    # Likes and shares (migration 047): videos show in the feed like posters.
    like_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    share_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow, server_default=func.now())


class OfferBanner(Base):
    """Paid big-banner (spotlight) placement of one offer in one PIN code, set by an admin."""
    __tablename__ = "offer_banners"
    __table_args__ = (
        CheckConstraint("pincode ~ '^[1-9][0-9]{5}$'"),
        CheckConstraint("amount_paise >= 0"),
        CheckConstraint("ends_at > starts_at"),
        Index("offer_banners_area_idx", "pincode", "ends_at"),
        Index("offer_banners_offer_idx", "offer_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    offer_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("offers.id", ondelete="CASCADE"), nullable=False)
    pincode: Mapped[str] = mapped_column(CHAR(6), nullable=False)
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow, server_default=func.now())
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    position: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=0, server_default=text("0"))
    amount_paise: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    note: Mapped[str] = mapped_column(String(200), nullable=False, default="", server_default="")
    created_by_auth_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow, server_default=func.now())


class OfferImage(Base):
    """2nd and 3rd swipe images of an offer (the 1st is offers.poster/thumb). Migration 041."""
    __tablename__ = "offer_images"
    __table_args__ = (Index("offer_images_offer_idx", "offer_id", "position"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    offer_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("offers.id", ondelete="CASCADE"), nullable=False)
    position: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=1, server_default=text("1"))
    image: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    image_type: Mapped[str] = mapped_column(String(12), nullable=False)
    thumb: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow, server_default=func.now())


class OfferReview(Base):
    """A customer's private review sent from the shop's table QR (no login). Only the shop owner sees it. Migration 043."""
    __tablename__ = "offer_reviews"
    __table_args__ = (
        CheckConstraint("rating BETWEEN 1 AND 5"),
        Index("offer_reviews_shop_idx", "shop_id", "created_at"),
        Index("offer_reviews_client_idx", "shop_id", "client_key", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    shop_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("offer_shops.id", ondelete="CASCADE"), nullable=False)
    rating: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    comment: Mapped[str] = mapped_column(String(500), nullable=False, default="", server_default=text("''"))
    name: Mapped[str] = mapped_column(String(40), nullable=False, default="", server_default=text("''"))
    # sha256 of the browser's random device id (or the IP) + shop: one review per device per shop per day.
    client_key: Mapped[str] = mapped_column(CHAR(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow, server_default=func.now())


class OfferDraw(Base):
    """A shop's lucky draw on the table QR page. One open draw per shop; the server picks the winner. Migration 044."""
    __tablename__ = "offer_draws"
    __table_args__ = (
        CheckConstraint("status IN ('open', 'done', 'cancelled')"),
        CheckConstraint("ends_at > starts_at"),
        Index("offer_draws_shop_idx", "shop_id", "created_at"),
        Index("offer_draws_one_open_idx", "shop_id", unique=True, postgresql_where=text("status = 'open'")),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    shop_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("offer_shops.id", ondelete="CASCADE"), nullable=False)
    prize: Mapped[str] = mapped_column(String(80), nullable=False)
    details: Mapped[str] = mapped_column(String(300), nullable=False, default="", server_default=text("''"))
    status: Mapped[str] = mapped_column(String(10), nullable=False, default="open", server_default=text("'open'"))
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow, server_default=func.now())
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    winner_entry_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    picked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow, server_default=func.now())


class OfferDrawEntry(Base):
    """One lucky-draw entry sent with a table-QR review (no login): one per bill number and one per mobile in a draw."""
    __tablename__ = "offer_draw_entries"
    __table_args__ = (
        CheckConstraint("mobile ~ '^[6-9][0-9]{9}$'"),
        UniqueConstraint("draw_id", "bill_no", name="offer_draw_entries_bill_key"),
        Index("offer_draw_entries_mobile_key", "draw_id", "mobile", unique=True),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    draw_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("offer_draws.id", ondelete="CASCADE"), nullable=False)
    bill_no: Mapped[str] = mapped_column(String(24), nullable=False)
    mobile: Mapped[str] = mapped_column(CHAR(10), nullable=False)
    name: Mapped[str] = mapped_column(String(40), nullable=False, default="", server_default=text("''"))
    client_key: Mapped[str] = mapped_column(CHAR(64), nullable=False)
    disqualified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=text("false"))
    consent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    # The review it came with (migration 045): entries need rating + review + bill + mobile.
    review_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("offer_reviews.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow, server_default=func.now())


class OfferShopContact(Base):
    """A customer who left their mobile on the shop's table-QR review form, agreeing to get offers. Migration 045."""
    __tablename__ = "offer_shop_contacts"
    __table_args__ = (
        CheckConstraint("mobile ~ '^[6-9][0-9]{9}$'"),
        UniqueConstraint("shop_id", "mobile", name="offer_shop_contacts_mobile_key"),
        Index("offer_shop_contacts_shop_idx", "shop_id", "last_seen_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    shop_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("offer_shops.id", ondelete="CASCADE"), nullable=False)
    mobile: Mapped[str] = mapped_column(CHAR(10), nullable=False)
    name: Mapped[str] = mapped_column(String(40), nullable=False, default="", server_default=text("''"))
    visits: Mapped[int] = mapped_column(Integer, nullable=False, default=1, server_default=text("1"))
    consent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow, server_default=func.now())
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow, server_default=func.now())



class OfferLoyaltyCard(Base):
    """A signed-in customer's loyalty card at a shop, with their mobile so the owner can find it. Migration 047."""
    __tablename__ = "offer_loyalty_cards"
    __table_args__ = (
        CheckConstraint("mobile ~ '^[6-9][0-9]{9}$'"),
        UniqueConstraint("shop_id", "mobile", name="offer_loyalty_cards_mobile_key"),
        UniqueConstraint("shop_id", "auth_user_id", name="offer_loyalty_cards_user_key"),
        Index("offer_loyalty_cards_user_idx", "auth_user_id"),
        Index("offer_loyalty_cards_shop_idx", "shop_id", "updated_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    shop_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("offer_shops.id", ondelete="CASCADE"), nullable=False)
    auth_user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    mobile: Mapped[str] = mapped_column(CHAR(10), nullable=False)
    name: Mapped[str] = mapped_column(String(40), nullable=False, default="", server_default=text("''"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow, server_default=func.now())


class OfferLoyaltyEntry(Base):
    """What the owner adds to a card: earn (+1 visit or +bill rupees) or claim (-need when a reward is given). unit
    ('visits' or 'spend') keeps the two apart if the owner switches mode. Migration 047."""
    __tablename__ = "offer_loyalty_entries"
    __table_args__ = (
        CheckConstraint("unit IN ('visits', 'spend')"),
        CheckConstraint("kind IN ('earn', 'claim')"),
        CheckConstraint("amount <> 0"),
        Index("offer_loyalty_entries_card_idx", "card_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    card_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("offer_loyalty_cards.id", ondelete="CASCADE"),
                                               nullable=False)
    unit: Mapped[str] = mapped_column(String(6), nullable=False)
    kind: Mapped[str] = mapped_column(String(5), nullable=False)
    amount: Mapped[int] = mapped_column(Integer, nullable=False)
    reward: Mapped[str] = mapped_column(String(80), nullable=False, default="", server_default=text("''"))
    note: Mapped[str] = mapped_column(String(40), nullable=False, default="", server_default=text("''"))
    created_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow, server_default=func.now())


class OfferVideoLike(Base):
    """One like per signed-in visitor per offer video. Migration 047."""
    __tablename__ = "offer_video_likes"
    __table_args__ = (Index("offer_video_likes_user_idx", "auth_user_id"),)

    video_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("offer_videos.id", ondelete="CASCADE"),
                                                primary_key=True)
    auth_user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow, server_default=func.now())


class OfferStatsDaily(Base):
    """Per offer per India day: card views, opens and shares. No FK to offers, so history outlives the poster. Migration 051."""
    __tablename__ = "offer_stats_daily"
    __table_args__ = (Index("offer_stats_daily_shop_idx", "shop_id", "day"), Index("offer_stats_daily_day_idx", "day"))

    offer_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    day: Mapped[date] = mapped_column(Date, primary_key=True)
    shop_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("offer_shops.id", ondelete="CASCADE"), nullable=False)
    views: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    opens: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    shares: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))


class OfferShopStatsDaily(Base):
    """Per shop per India day: shop page views and contact taps. Migration 051."""
    __tablename__ = "offer_shop_stats_daily"
    __table_args__ = (Index("offer_shop_stats_daily_day_idx", "day"),)

    shop_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("offer_shops.id", ondelete="CASCADE"), primary_key=True)
    day: Mapped[date] = mapped_column(Date, primary_key=True)
    views: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    calls: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    whatsapp: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    maps: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    shares: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    scans: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    orders: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))


class OfferShopReach(Base):
    """Per shop per India day: activity by hour ('hour', '00'-'23') and visitor postal district ('area', '636'). Migration 051."""
    __tablename__ = "offer_shop_reach"
    __table_args__ = (CheckConstraint("kind IN ('hour', 'area')", name="offer_shop_reach_kind_check"),
                      Index("offer_shop_reach_day_idx", "day"))

    shop_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("offer_shops.id", ondelete="CASCADE"), primary_key=True)
    day: Mapped[date] = mapped_column(Date, primary_key=True)
    kind: Mapped[str] = mapped_column(String(4), primary_key=True)
    key: Mapped[str] = mapped_column(String(3), primary_key=True)
    hits: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))


class OfferSearchStats(Base):
    """Anonymous feed searches and taps per India day, for the admin dashboard. Migration 051."""
    __tablename__ = "offer_search_stats"
    __table_args__ = (CheckConstraint("kind IN ('search', 'category', 'product', 'tab', 'area', 'hour', 'deal')",
                                      name="offer_search_stats_kind_check"),)

    day: Mapped[date] = mapped_column(Date, primary_key=True)
    kind: Mapped[str] = mapped_column(String(8), primary_key=True)
    term: Mapped[str] = mapped_column(String(40), primary_key=True)
    hits: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))


class OfferResult(Base):
    """An offer's results, copied when the offer is deleted (the owner's "Past offers"). Migration 051."""
    __tablename__ = "offer_results"
    __table_args__ = (Index("offer_results_shop_idx", "shop_id", "ends_at"),)

    offer_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    shop_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("offer_shops.id", ondelete="CASCADE"), nullable=False)
    title: Mapped[str] = mapped_column(String(80), nullable=False)
    discount_label: Mapped[str | None] = mapped_column(String(24))
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    view_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    click_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    share_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    like_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    redeem_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default=text("0"))
    archived_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow, server_default=func.now())
