"""Request and response contracts for Namma Ooru Offers."""
from datetime import date, datetime, time
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.features.offers import rules
from app.features.showcases.links import parse_video_link

Category = Literal[rules.CATEGORIES]  # type: ignore[valid-type]
Festival = Literal[rules.FESTIVALS]  # type: ignore[valid-type]
RedeemMode = Literal[rules.REDEEM_MODES]  # type: ignore[valid-type]
DealType = Literal[rules.DEAL_TYPES]  # type: ignore[valid-type]
Tab = Literal["trending", "live", "new", "ending", "liked", "festival"]


class Strict(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")


# ---------- owner input ----------


class ShopInput(Strict):
    name: str = Field(min_length=2, max_length=80)
    category: Category
    about: str = Field(default="", max_length=300)
    phone: str = Field(min_length=6, max_length=20)
    whatsapp: str | None = Field(default=None, max_length=20)
    address: str = Field(min_length=4, max_length=200)
    area: str = Field(default="", max_length=100)
    district: str = Field(default="", max_length=100)
    pincode: str = Field(pattern=r"^[1-9][0-9]{5}$")
    maps_url: str | None = Field(default=None, max_length=500)
    order_url: str | None = Field(default=None, max_length=500)
    # Shown to happy customers after a 4-5 star review on the table QR page (migration 043).
    google_review_url: str | None = Field(default=None, max_length=500)
    # "Order on WhatsApp" sheet on the shop page (migration 047): pickup is always offered while takes_orders is on.
    takes_orders: bool = True
    home_delivery: bool = False
    table_booking: bool = False
    order_note: str = Field(default="", max_length=120)
    profile_id: UUID | None = None
    # Public star rating (migration 053): show the average of the table-QR reviews (3+). None = keep as is.
    show_rating: bool | None = None
    # Admins only: the owner's Google email. The shop moves to that owner when they sign in with it.
    owner_email: str | None = Field(default=None, max_length=254)

    @field_validator("owner_email")
    @classmethod
    def valid_owner_email(cls, value: str | None) -> str | None:
        return rules.owner_email(value)

    @field_validator("phone")
    @classmethod
    def valid_phone(cls, value: str) -> str:
        return rules.phone_number(value)

    @field_validator("whatsapp")
    @classmethod
    def valid_whatsapp(cls, value: str | None) -> str | None:
        return rules.phone_number(value, mobile=True, required=False)

    @field_validator("maps_url")
    @classmethod
    def valid_maps(cls, value: str | None) -> str | None:
        return rules.https_url(value, maps=True)

    @field_validator("order_url")
    @classmethod
    def valid_order(cls, value: str | None) -> str | None:
        return rules.https_url(value)

    @field_validator("google_review_url")
    @classmethod
    def valid_google_review(cls, value: str | None) -> str | None:
        return rules.google_review_url(value)


class OfferText(Strict):
    title: str = Field(min_length=3, max_length=80)
    details: str = Field(default="", max_length=400)
    discount_label: str = Field(default="", max_length=24)
    coupon_code: str | None = Field(default=None, max_length=30)
    order_url: str | None = Field(default=None, max_length=500)
    video_url: str | None = Field(default=None, max_length=500)
    festival: Festival | None = None
    # Product types (migration 048). None (field left out) keeps the offer's current tags when editing.
    tags: list[str] | None = Field(default=None, max_length=20)
    # "First N customers" (migration 049): null = off. Left out = keep the offer's current setting.
    redeem_limit: int | None = Field(default=None, ge=1, le=rules.MAX_REDEEM_LIMIT)
    redeem_mode: RedeemMode = "visit"
    # Deal type (migration 053): one of rules.DEAL_TYPES, or "auto"/null to detect it from the text. Left out when
    # editing = keep the owner's earlier choice. discount_pct (1-95) is optional; it is worked out when missing.
    deal_type: DealType | Literal["auto"] | None = None
    discount_pct: int | None = Field(default=None, ge=1, le=rules.MAX_DISCOUNT_PCT)
    ends_on: date | None = None
    # India time; both empty = live all day.
    open_time: time | None = None
    close_time: time | None = None

    @model_validator(mode="after")
    def valid_hours(self) -> "OfferText":
        self.open_time, self.close_time = rules.daily_hours(self.open_time, self.close_time)
        return self

    @field_validator("coupon_code")
    @classmethod
    def valid_coupon(cls, value: str | None) -> str | None:
        return rules.coupon(value)

    @field_validator("tags")
    @classmethod
    def valid_tags(cls, value: list[str] | None) -> list[str] | None:
        return rules.offer_tags(value)

    @field_validator("order_url")
    @classmethod
    def valid_order(cls, value: str | None) -> str | None:
        return rules.https_url(value)

    @field_validator("video_url")
    @classmethod
    def valid_video(cls, value: str | None) -> str | None:
        return parse_video_link(value).url if value and value.strip() else None


class OfferCreate(OfferText):
    # Base64 or data URL. The browser resizes to 1080x1350 (poster) and 540x675 JPEG (thumbnail).
    poster: str = Field(min_length=16, max_length=620_000)
    thumb: str = Field(min_length=16, max_length=125_000)


class TodayStatusInput(Strict):
    """'live' clears today's status. 'starts_at' needs `at` (India time) or `in_minutes`."""
    status: Literal["live", "out_of_stock", "crowded", "ending_soon", "starts_at"]
    at: time | None = None
    in_minutes: int | None = Field(default=None, ge=rules.MIN_START_DELAY_MINUTES, le=rules.MAX_START_DELAY_MINUTES)


class GrantPackInput(Strict):
    """Admin gives a poster pack or a QR plan (fee collected offline). Empty values use the normal pack settings."""
    kind: Literal["posters", "qr"] = "posters"
    amount_paise: int = Field(ge=0, le=10_000_000)
    note: str = Field(default="", max_length=200)
    slots: int | None = Field(default=None, ge=1, le=20)
    video_slots: int | None = Field(default=None, ge=0, le=20)
    days: int | None = Field(default=None, ge=1, le=365)


class BannerInput(Strict):
    pincode: str = Field(pattern=r"^[1-9][0-9]{5}$")
    days: int = Field(default=7, ge=1, le=rules.MAX_BANNER_DAYS)
    amount_paise: int = Field(default=0, ge=0, le=10_000_000)
    note: str = Field(default="", max_length=200)
    position: int = Field(default=0, ge=0, le=9)


class VideoText(Strict):
    title: str = Field(min_length=2, max_length=80)
    description: str = Field(default="", max_length=300)
    ends_on: date | None = None


class VideoCreate(VideoText):
    source_url: str = Field(min_length=8, max_length=500)
    # Base64 / data URL JPEG cover (9:16). Required for Instagram reels; optional for YouTube.
    cover: str | None = Field(default=None, max_length=210_000)

    @field_validator("source_url")
    @classmethod
    def valid_video(cls, value: str) -> str:
        return parse_video_link(value).url


class ImageInput(Strict):
    """One more swipe image for an offer (same sizes as the poster)."""
    poster: str = Field(min_length=16, max_length=620_000)
    thumb: str = Field(min_length=16, max_length=125_000)


class PauseInput(Strict):
    paused: bool


class RelaunchInput(Strict):
    ends_on: date | None = None


class MenuImageInput(Strict):
    image: str = Field(min_length=16, max_length=410_000)


class PackOrderInput(Strict):
    shop_id: UUID
    kind: Literal["posters", "boost", "qr"] = "posters"
    offer_id: UUID | None = None


class PaymentProof(Strict):
    razorpay_order_id: str = Field(min_length=6, max_length=64)
    razorpay_payment_id: str = Field(min_length=6, max_length=64)
    razorpay_signature: str = Field(min_length=16, max_length=256)


# ---------- visitor input ----------


class VoteInput(Strict):
    value: Literal[-1, 0, 1]


class VideoLikeInput(Strict):
    liked: bool


class ReportInput(Strict):
    reason: Literal[rules.REPORT_REASONS]  # type: ignore[valid-type]
    note: str = Field(default="", max_length=300)


class EventInput(Strict):
    kind: Literal["view", "share", "click"]
    offer_ids: list[UUID] = Field(min_length=1, max_length=30)
    # The visitor's chosen PIN code; only its postal district (first 3 digits) is kept, for "where viewers are".
    near: str | None = Field(default=None, pattern=r"^[1-9][0-9]{5}$")


class ShopEventInput(Strict):
    kind: Literal["view", "call", "whatsapp", "maps", "share", "scan", "order"]
    near: str | None = Field(default=None, pattern=r"^[1-9][0-9]{5}$")


class ReviewInput(Strict):
    """A customer's review from the table QR (no login; `device` is a random id the browser keeps).

    Mobile is optional; with `consent` it joins the shop's customer list. While the shop runs a lucky draw, rating +
    review + bill number + mobile together enter it (one entry per mobile and per bill)."""
    rating: int = Field(ge=1, le=5)
    comment: str = Field(default="", max_length=500)
    name: str = Field(default="", max_length=40)
    device: str | None = Field(default=None, pattern=r"^[A-Za-z0-9_-]{8,64}$")
    bill_no: str | None = Field(default=None, max_length=40)
    mobile: str | None = Field(default=None, max_length=20)
    consent: bool = False

    @field_validator("bill_no")
    @classmethod
    def valid_bill(cls, value: str | None) -> str | None:
        return rules.bill_number(value) if value and value.strip() else None

    @field_validator("mobile")
    @classmethod
    def valid_mobile(cls, value: str | None) -> str | None:
        return rules.phone_number(value, mobile=True, required=False)


class DrawInput(Strict):
    """Owner starts a lucky draw: the prize, optional rules, and the last day (India time) entries are taken."""
    prize: str = Field(min_length=3, max_length=80)
    details: str = Field(default="", max_length=300)
    ends_on: date


class LoyaltyTierInput(Strict):
    need: int = Field(ge=1, le=rules.LOYALTY_NEED_RANGE["spend"][1])
    reward: str = Field(max_length=80)


class LoyaltyInput(Strict):
    """Owner's loyalty card: per visit or per spend (None turns it off) and 1-3 rewards (need = visits or rupees)."""
    mode: Literal["visits", "spend"] | None = None
    tiers: list[LoyaltyTierInput] = Field(default_factory=list, max_length=rules.LOYALTY_MAX_TIERS)


class JoinCardInput(Strict):
    """A signed-in customer creates their loyalty card at a shop with their mobile (the owner finds it by mobile)."""
    shop: str = Field(pattern=r"^[a-z0-9]{6,16}$")
    # Ignored once WhatsApp sign-in is on: the card uses the account's WhatsApp-verified mobile.
    mobile: str | None = Field(default=None, max_length=20)
    name: str = Field(default="", max_length=40)

    @field_validator("mobile")
    @classmethod
    def valid_mobile(cls, value: str | None) -> str | None:
        return rules.phone_number(value, mobile=True, required=False)


class EarnInput(Strict):
    """Owner adds to a card: per visit = +1 (amount ignored); per spend = the bill in rupees. note = bill number (optional)."""
    amount: int | None = Field(default=None, ge=1, le=rules.LOYALTY_MAX_BILL)
    note: str = Field(default="", max_length=40)


class RedeemInput(Strict):
    """Owner records a customer who got a "first N customers" offer: the customer's 6-digit claim code (from their
    WhatsApp-verified account), or their mobile typed in (email optional)."""
    code: str | None = Field(default=None, pattern=r"^[0-9]{6}$")
    mobile: str | None = Field(default=None, max_length=20)
    email: str | None = Field(default=None, max_length=254)

    @field_validator("mobile")
    @classmethod
    def valid_mobile(cls, value: str | None) -> str | None:
        return rules.phone_number(value, mobile=True, required=False)

    @model_validator(mode="after")
    def code_or_mobile(self) -> "RedeemInput":
        if bool(self.code) == bool(self.mobile):
            raise ValueError("Enter the customer's code or their mobile number.")
        return self

    @field_validator("email")
    @classmethod
    def valid_email(cls, value: str | None) -> str | None:
        return rules.customer_email(value)


class ClaimInput(Strict):
    """Owner gives one reward (picked by its need); that amount is taken off the card."""
    need: int = Field(ge=1)


class MemberInput(Strict):
    phone: str | None = Field(default=None, max_length=20)
    pincode: str | None = Field(default=None, pattern=r"^[1-9][0-9]{5}$")

    @field_validator("phone")
    @classmethod
    def valid_phone(cls, value: str | None) -> str | None:
        return rules.phone_number(value, mobile=True, required=False)


# ---------- public output ----------


class ShopBrief(BaseModel):
    slug: str
    name: str
    category: str
    area: str
    district: str
    pincode: str
    # The shop's phone or WhatsApp is its owner's WhatsApp-verified mobile ("✅ Verified shop", migration 050).
    verified: bool = False
    # Average stars of table-QR reviews, only when the owner shows it and there are 3+ reviews (migration 053).
    rating: float | None = None
    rating_count: int = 0


class LoyaltyTier(BaseModel):
    need: int
    reward: str


class LoyaltyPublic(BaseModel):
    """A shop's loyalty card for customers: per visit or per spend and its rewards (smallest first)."""
    mode: str
    tiers: list[LoyaltyTier]


class LoyaltyEntryOut(BaseModel):
    """earn: +1 visit or +bill rupees; claim: a reward given (amount is negative)."""
    id: UUID
    kind: str
    amount: int
    reward: str
    note: str
    created_at: datetime
    can_undo: bool = False


class CardProgress(BaseModel):
    """balance = what counts now (6-month expiry, rewards deducted); ready = rewards that can be given now."""
    balance: int
    ready: list[LoyaltyTier]
    next: LoyaltyTier | None
    remaining: int | None
    rewards_given: int


class MonthTotal(BaseModel):
    month: str
    amount: int


class MyCard(CardProgress):
    """The signed-in customer's card at one shop, with monthly totals for the last 6 months."""
    id: UUID
    shop: ShopBrief
    mode: str | None
    tiers: list[LoyaltyTier]
    name: str
    mobile: str
    open: bool
    months: list[MonthTotal]
    recent: list[LoyaltyEntryOut]
    created_at: datetime


class OfferImageOut(BaseModel):
    # "cover" for the first image, else the offer_images id.
    id: str
    url: str
    thumb_url: str


class OfferCard(BaseModel):
    id: UUID
    slug: str
    title: str
    details: str
    discount_label: str
    coupon_code: str | None
    order_url: str | None
    video_url: str | None
    festival: str | None
    tags: list[str]
    # Deal type; deal_auto = detected from the text (the page says it may not be exact). discount_pct for filters.
    deal_type: str | None = None
    deal_auto: bool = False
    discount_pct: int | None = None
    # "First N customers": limit null = not limited. book_whatsapp = number to book on (redeem_mode 'whatsapp' only).
    redeem_limit: int | None
    redeem_count: int
    redeem_mode: str
    book_whatsapp: str | None
    poster_url: str
    thumb_url: str
    starts_at: datetime
    ends_at: datetime
    created_at: datetime
    boosted: bool
    like_count: int
    # Daily hours ("HH:MM", India time) or null for all day; live_state is worked out at request time.
    open_time: str | None
    close_time: str | None
    live_state: Literal[rules.LIVE_STATES]  # type: ignore[valid-type]
    live_time: str | None
    # All swipe images, first = poster_url/thumb_url.
    images: list[OfferImageOut]
    shop: ShopBrief


class RedemptionOut(BaseModel):
    id: UUID
    mobile: str
    email: str | None
    # When the owner confirmed it (or typed it in).
    created_at: datetime
    # Confirmed with the customer's claim code from their WhatsApp-verified account.
    verified: bool = False


class MyRedeemCode(BaseModel):
    """A customer's claim code for a "first N customers" offer (shown at the counter or sent on WhatsApp)."""
    offer_id: UUID
    code: str
    mobile: str
    confirmed: bool
    limit: int | None
    count: int


class RedemptionPage(BaseModel):
    """An offer's recorded customers (newest first) with its limit and count."""
    offer_id: UUID
    title: str
    limit: int | None
    count: int
    mode: str
    results: list[RedemptionOut]
    total: int
    page: int
    page_size: int


class OfferPage(BaseModel):
    results: list[OfferCard]
    total: int
    page: int
    page_size: int


class SpotlightItem(OfferCard):
    sponsored: bool


class SpotlightOut(BaseModel):
    results: list[SpotlightItem]


class VideoCard(BaseModel):
    id: UUID
    title: str
    description: str
    source_url: str
    platform: Literal["youtube", "instagram"]
    cover_url: str
    ends_at: datetime
    shop: ShopBrief
    like_count: int = 0


class VideoPage(BaseModel):
    results: list[VideoCard]
    total: int
    page: int
    page_size: int


class MenuPageOut(BaseModel):
    id: UUID
    kind: Literal["image", "pdf"]
    url: str
    size_bytes: int


class PublicShop(ShopBrief):
    about: str
    phone: str
    whatsapp: str | None
    address: str
    maps_url: str | None
    order_url: str | None
    takes_orders: bool
    home_delivery: bool
    table_booking: bool
    order_note: str
    profile_id: UUID | None
    plan_active: bool
    cover_url: str | None
    offer_count: int


class ShopPage(BaseModel):
    results: list[PublicShop]
    total: int
    page: int
    page_size: int


class ShopDetail(PublicShop):
    offers: list[OfferCard]
    menu: list[MenuPageOut]
    videos: list[VideoCard]
    loyalty: LoyaltyPublic | None = None


class OfferDetail(OfferCard):
    shop_detail: PublicShop


class PublicDraw(BaseModel):
    id: UUID
    prize: str
    details: str
    ends_at: datetime


class DrawWinnerPublic(BaseModel):
    """Shown on the QR page for a few days after the pick: first name (if given) and the bill's last digits only."""
    prize: str
    name: str
    bill_hint: str
    picked_at: datetime


class QrShop(ShopBrief):
    """What the table QR page needs: contact, menu and whether reviews are open (QR plan or trial running)."""
    about: str
    phone: str
    whatsapp: str | None
    address: str
    maps_url: str | None
    order_url: str | None
    menu: list[MenuPageOut]
    offer_count: int
    reviews_open: bool
    draw: PublicDraw | None
    last_winner: DrawWinnerPublic | None
    loyalty: LoyaltyPublic | None = None


class ReviewResult(BaseModel):
    ok: bool
    # Only after a 4-5 star review, when the shop added its Google review link.
    google_review_url: str | None
    # Entered in the running lucky draw with this bill (all four fields were given).
    draw_entered: bool = False
    bill_no: str | None = None
    draw_ends_at: datetime | None = None
    # The mobile was saved to the shop's customer list (with consent).
    contact_saved: bool = False


# ---------- owner output ----------


class BannerOut(BaseModel):
    id: UUID
    pincode: str
    starts_at: datetime
    ends_at: datetime
    position: int
    amount_paise: int
    note: str


class OwnerVideo(VideoCard):
    status: str
    hidden_reason: str | None
    live: bool
    play_count: int
    share_count: int = 0
    starts_at: datetime
    # Latest end date the owner can pick (its pack, or a newer pack with a free video slot; max days from the start).
    max_end_date: date | None = None


class PackOut(BaseModel):
    id: UUID
    kind: str
    source: str
    video_slots: int
    note: str | None
    slots: int
    used: int
    days: int
    amount_paise: int
    paid_at: datetime | None
    expires_at: datetime | None
    offer_id: UUID | None


class OwnerOffer(OfferCard):
    status: str
    hidden_reason: str | None
    live: bool
    view_count: int
    share_count: int
    click_count: int
    boosted_until: datetime | None
    pack_id: UUID
    banners: list[BannerOut]
    paused: bool
    # Latest end date the owner can pick (its pack, or a newer pack with a free poster slot; max days from the start).
    max_end_date: date | None = None


class DrawEntryOut(BaseModel):
    id: UUID
    bill_no: str
    # Masked (98•••••210) except for the picked winner.
    mobile: str
    name: str
    created_at: datetime
    disqualified: bool
    winner: bool


class DrawOut(BaseModel):
    id: UUID
    prize: str
    details: str
    status: str
    starts_at: datetime
    ends_at: datetime
    # Open and still taking entries.
    running: bool
    entry_count: int
    picked_at: datetime | None
    winner: DrawEntryOut | None


class DrawEntryPage(BaseModel):
    draw: DrawOut
    results: list[DrawEntryOut]
    total: int
    page: int
    page_size: int


class OwnerShop(BaseModel):
    id: UUID
    slug: str
    name: str
    # "✅ Verified shop": phone or WhatsApp is the owner's WhatsApp-verified mobile.
    phone_verified: bool = False
    # The owner shows the average star rating publicly (shown with 3+ reviews).
    show_rating: bool = False
    category: str
    about: str
    phone: str
    whatsapp: str | None
    address: str
    area: str
    district: str
    pincode: str
    maps_url: str | None
    order_url: str | None
    profile_id: UUID | None
    status: str
    admin_note: str | None
    owner_email: str | None
    claimed: bool
    view_count: int
    call_count: int
    whatsapp_count: int
    maps_count: int
    share_count: int
    ever_paid: bool
    free_slots: int
    free_video_slots: int
    # First free offers: used / left (per shop phone or owner account) and whether one is running now.
    free_used: int
    free_left: int
    free_running: bool
    # Table QR (migration 043): the plan end (None = no plan), whether the 30-day trial is still available,
    # whether menus can be added (any poster pack or QR plan ever), scans and private review summary.
    google_review_url: str | None
    scan_count: int
    qr_until: datetime | None
    qr_trial_available: bool
    menu_allowed: bool
    review_count: int
    review_avg: float | None
    reviews_new: int
    # Lucky draws (migration 044): the open one first, then the last few finished ones.
    draws: list[DrawOut]
    # Customers who left their mobile for offers (migration 045).
    contact_count: int
    # WhatsApp orders and loyalty card (migration 047): orders are counted, not stored.
    takes_orders: bool
    home_delivery: bool
    table_booking: bool
    order_note: str
    order_count: int
    loyalty_mode: str | None
    loyalty_tiers: list[LoyaltyTier]
    loyalty_cards: int
    last_end_date: date | None
    # Latest end date for a new video (the pack with a free video slot that runs longest).
    video_last_end_date: date | None = None
    packs: list[PackOut]
    offers: list[OwnerOffer]
    videos: list[OwnerVideo]
    menu: list[MenuPageOut]


class Pricing(BaseModel):
    available: bool
    pack_amount_paise: int
    pack_posters: int
    pack_days: int
    pack_videos: int
    free_publishes: int
    free_days: int
    free_videos: int
    qr_amount_paise: int
    qr_days: int
    qr_trial_days: int
    max_draw_days: int
    boost_amount_paise: int
    boost_days: int
    default_days: int
    max_days: int
    categories: list[str]
    festivals: list[str]
    # Category -> its product types, in chip order.
    product_types: dict[str, list[str]]
    max_poster_kb: int
    max_menu_image_kb: int
    max_menu_images: int
    max_menu_pdf_kb: int


class ContactOut(BaseModel):
    id: UUID
    mobile: str
    name: str
    visits: int
    created_at: datetime
    last_seen_at: datetime


class ContactPage(BaseModel):
    results: list[ContactOut]
    total: int
    page: int
    page_size: int


class OwnerCard(CardProgress):
    """A customer's card for the owner: found by mobile; recent entries with undo for the last 24 hours."""
    id: UUID
    mobile: str
    name: str
    last_reward_at: datetime | None
    last_at: datetime
    recent: list[LoyaltyEntryOut]


class LoyaltyPage(BaseModel):
    results: list[OwnerCard]
    total: int
    page: int
    page_size: int
    mode: str | None
    tiers: list[LoyaltyTier]


class ReviewOut(BaseModel):
    id: UUID
    rating: int
    comment: str
    name: str
    created_at: datetime
    # Arrived after the owner last opened their reviews.
    new: bool


class ReviewPage(BaseModel):
    results: list[ReviewOut]
    total: int
    page: int
    page_size: int
    average: float | None
    # Number of 1..5 star reviews.
    counts: list[int]


class OwnerDashboard(BaseModel):
    shops: list[OwnerShop]
    pricing: Pricing
    member_phone: str | None
    # Admins see shops across the platform (searchable) and the admin tools.
    is_admin: bool
    claimed: int


# ---------- admin ----------


class AdminOffer(BaseModel):
    id: UUID
    slug: str
    title: str
    discount_label: str
    details: str
    status: str
    hidden_reason: str | None
    auto_check: str
    thumb_url: str
    shop_id: UUID
    shop_name: str
    shop_slug: str
    shop_status: str
    pincode: str
    like_count: int
    dislike_count: int
    report_count: int
    view_count: int
    starts_at: datetime
    ends_at: datetime
    created_at: datetime
    paused: bool
    # Admin URLs of the 2nd/3rd swipe images (shown even when the offer is hidden).
    image_urls: list[str]


class AdminReport(BaseModel):
    id: UUID
    offer_id: UUID
    reason: str
    note: str
    created_at: datetime


class AdminStatus(Strict):
    status: Literal["active", "hidden"]
    note: str = Field(default="", max_length=200)


class AdminSummary(BaseModel):
    shops: int
    live_offers: int
    hidden_offers: int
    paid_packs_30d: int
    revenue_paise_30d: int
    banner_revenue_paise_30d: int


# ---------- analytics (migration 051) ----------


class StatTotals(BaseModel):
    """Offer cards seen in the feed (views), offers opened (opens) and shared, plus shop page views and contact taps."""
    views: int = 0
    opens: int = 0
    shares: int = 0
    shop_views: int = 0
    calls: int = 0
    whatsapp: int = 0
    maps: int = 0
    orders: int = 0
    scans: int = 0
    shop_shares: int = 0
    feeds: int = 0


class StatDay(StatTotals):
    day: date


class AreaHits(BaseModel):
    area: str
    name: str | None = None
    hits: int


class TermHits(BaseModel):
    term: str
    hits: int


class OfferResultOut(BaseModel):
    """One offer's results: all-time totals, plus views/opens within the chosen period."""
    offer_id: UUID
    slug: str | None = None
    title: str
    discount_label: str | None = None
    starts_at: datetime
    ends_at: datetime
    status: Literal["live", "paused", "ended", "hidden", "deleted"]
    views: int = 0
    opens: int = 0
    shares: int = 0
    likes: int = 0
    redeemed: int = 0
    open_rate: float | None = None
    period_views: int = 0
    period_opens: int = 0


class ShopAnalytics(BaseModel):
    days: int
    since: date
    until: date
    totals: StatTotals
    previous: StatTotals
    series: list[StatDay]
    hours: list[int]
    peak_hour: int | None = None
    areas: list[AreaHits]
    offers: list[OfferResultOut]


class TopOffer(BaseModel):
    offer_id: UUID
    slug: str | None = None
    title: str
    shop_name: str
    shop_slug: str
    category: str
    views: int
    opens: int
    shares: int
    open_rate: float | None = None


class TopShop(BaseModel):
    shop_id: UUID
    slug: str
    name: str
    category: str
    area: str
    views: int
    opens: int
    shop_views: int
    contacts: int


class CategoryStats(BaseModel):
    category: str
    views: int
    opens: int
    contacts: int


class AdminAnalytics(BaseModel):
    days: int
    since: date
    until: date
    totals: StatTotals
    previous: StatTotals
    series: list[StatDay]
    hours: list[int]
    peak_hour: int | None = None
    new_shops: int
    new_offers: int
    active_shops: int
    top_offers: list[TopOffer]
    top_shops: list[TopShop]
    categories: list[CategoryStats]
    visitor_areas: list[AreaHits]
    viewer_areas: list[AreaHits]
    searches: list[TermHits]
    products: list[TermHits]
    category_taps: list[TermHits]
    tabs: list[TermHits]
    deals: list[TermHits] = []
