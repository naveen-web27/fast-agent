"""Validation models owned by the authentication and onboarding feature."""
import re
from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator

from app.core.links import normalize_url
from app.core.location import normalize_pincode

Role = Literal["customer", "expert", "company_admin", "platform_admin", "worker"]
OnboardingRole = Literal["customer", "expert", "company_admin", "worker"]


def normalize_phone(value: str | None) -> str | None:
    """Return the number in E.164 form (e.g. +919876543210), or raise if it looks mistyped."""
    if value is None:
        return None
    compact = re.sub(r"[\s()-]", "", value)
    if not compact:
        return None
    if compact.startswith("+91"):
        if not re.fullmatch(r"\+91[6-9]\d{9}", compact):
            raise ValueError("Enter a valid 10-digit Indian mobile number")
    elif not re.fullmatch(r"\+[1-9]\d{6,14}", compact):
        raise ValueError("Enter the mobile number with its country code, e.g. +91 9876543210")
    return compact


class OnboardingRequest(BaseModel):
    """Profile information collected after an identity provider verified the user."""

    full_name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    phone: str | None = Field(default=None, max_length=30)
    role: OnboardingRole
    city: str | None = Field(default=None, max_length=100)
    preferred_language: str | None = Field(default=None, max_length=50)
    interest: str | None = Field(default=None, max_length=120)
    interests: list[str] = Field(default_factory=list, max_length=20)
    primary_service: str | None = Field(default=None, max_length=120)
    years_experience: int | None = Field(default=None, ge=0, le=80)
    credential_number: str | None = Field(default=None, max_length=160)
    company_name: str | None = Field(default=None, max_length=160)
    work_email: EmailStr | None = None
    website: str | None = Field(default=None, max_length=255)
    business_registration: str | None = Field(default=None, max_length=160)
    # Workers: neighbourhood within the city, and the mandatory 18+ confirmation.
    area: str | None = Field(default=None, max_length=100)
    adult_confirmed: bool = False
    # Workers: on-site / remote / hybrid, and where they'd like to work (optional).
    work_mode: Literal["onsite", "remote", "hybrid"] | None = None
    preferred_location: str | None = Field(default=None, max_length=160)
    pincode: str | None = Field(default=None, max_length=10)
    # Area name picked with the PIN, e.g. "Idappadi".
    locality: str | None = Field(default=None, max_length=120)
    # Key from a worker's personal link: sign-up attaches that existing profile instead of making a new one.
    worker_key: str | None = Field(default=None, min_length=16, max_length=64)

    @field_validator("pincode")
    @classmethod
    def _pincode(cls, value: str | None) -> str | None:
        return normalize_pincode(value)

    @model_validator(mode="after")
    def _provider_location(self):
        # Providers and workers are ranked by distance, so they must say where they work.
        if self.role in ("expert", "company_admin", "worker") and not self.pincode:
            raise ValueError("Enter your 6-digit PIN code")
        return self

    @model_validator(mode="after")
    def _worker_fields(self):
        if self.role == "worker":
            if not self.adult_confirmed:
                raise ValueError("Workers must be 18 or older")
            if len((self.primary_service or "").strip()) < 2:
                raise ValueError("Enter the main work you do")
            if len((self.city or "").strip()) < 2:
                raise ValueError("Enter your city")
            if self.years_experience is not None and self.years_experience > 70:
                raise ValueError("Years of experience must be 70 or less")
        return self

    @field_validator("phone")
    @classmethod
    def _validate_phone(cls, value: str | None) -> str | None:
        return normalize_phone(value)

    @field_validator("interests")
    @classmethod
    def _clean_interests(cls, values: list[str]) -> list[str]:
        cleaned = [value.strip()[:120] for value in values if value and value.strip()]
        return list({value.lower(): value for value in cleaned}.values())


class PhoneCheckRequest(BaseModel):
    phone: str = Field(min_length=1, max_length=30)

    @field_validator("phone")
    @classmethod
    def _validate_phone(cls, value: str) -> str:
        normalized = normalize_phone(value)
        if normalized is None:
            raise ValueError("Enter your mobile number")
        return normalized


class PhoneCheckResponse(BaseModel):
    available: bool
    message: str | None = None


class UserResponse(BaseModel):
    """Onboarding result returned to the frontend."""

    id: UUID
    full_name: str
    email: EmailStr
    role: Role
    interests: list[str]
    onboarding_status: Literal["complete", "verification_pending"]
    subscription_tier: Literal["free", "pro", "enterprise"] = "free"
    subscription_expires_at: str | None = None
    looking_for_help: bool = True
    need_fulfilled_at: datetime | None = None
    bio: str | None = None
    city: str | None = None
    pincode: str | None = None
    locality: str | None = None
    avatar_url: str | None = None
    member_since: datetime | None = None


class MyProfileUpdate(BaseModel):
    """The light customer profile. Only the fields sent are changed."""

    full_name: str | None = Field(default=None, min_length=2, max_length=120)
    bio: str | None = Field(default=None, max_length=1000)
    city: str | None = Field(default=None, max_length=100)
    pincode: str | None = Field(default=None, max_length=10)
    locality: str | None = Field(default=None, max_length=120)
    avatar_url: str | None = Field(default=None, max_length=500)
    interests: list[str] | None = Field(default=None, max_length=20)

    @field_validator("pincode")
    @classmethod
    def _pincode(cls, value: str | None) -> str | None:
        return normalize_pincode(value)

    @field_validator("avatar_url")
    @classmethod
    def _avatar(cls, value: str | None) -> str | None:
        return normalize_url(value) if value and value.strip() else None

    @field_validator("interests")
    @classmethod
    def _clean_interests(cls, values: list[str] | None) -> list[str] | None:
        if values is None:
            return None
        cleaned: dict[str, str] = {}
        for value in values:
            interest = value.strip()[:120]
            if interest:
                cleaned.setdefault(interest.casefold(), interest)
        return list(cleaned.values())


class ExpertProfileRequest(BaseModel):
    """Fields needed to add a personal expert listing to an existing account."""

    headline: str = Field(min_length=2, max_length=160)
    bio: str | None = Field(default=None, max_length=2000)
    city: str | None = Field(default=None, max_length=100)
    pincode: str | None = Field(default=None, max_length=10)
    primary_service: str | None = Field(default=None, max_length=120)
    years_experience: int | None = Field(default=None, ge=0, le=80)
    languages: list[str] = Field(default_factory=list)

    @field_validator("pincode")
    @classmethod
    def _pincode(cls, value: str | None) -> str | None:
        return normalize_pincode(value)


class ExpertProfileSummary(BaseModel):
    id: UUID
    headline: str
    verification: Literal["pending", "verified", "rejected"]
    average_rating: float
    review_count: int
    resolved_clients_count: int
    show_resolved_count: bool
    plan_active: bool = False
    plan_expires_at: datetime | None = None
    # No PIN code on the listing, so it can't be ranked by distance; the app asks the owner to add one.
    location_missing: bool = False


class CompanyRequest(BaseModel):
    """Fields needed to register a new company and become its first admin."""

    company_name: str = Field(min_length=2, max_length=160)
    work_email: EmailStr
    website: str | None = Field(default=None, max_length=255)
    city: str | None = Field(default=None, max_length=100)
    pincode: str | None = Field(default=None, max_length=10)
    primary_service: str | None = Field(default=None, min_length=2, max_length=120)
    business_registration: str | None = Field(default=None, max_length=160)

    @field_validator("pincode")
    @classmethod
    def _pincode(cls, value: str | None) -> str | None:
        return normalize_pincode(value)


class CompanyMembership(BaseModel):
    organization_id: UUID
    profile_id: UUID | None
    name: str
    member_role: Literal["admin", "staff"]
    verification: Literal["pending", "verified", "rejected"]
    email_domain_verified: bool
    resolved_clients_count: int
    show_resolved_count: bool
    plan_active: bool = False
    plan_expires_at: datetime | None = None
    location_missing: bool = False


class WorkerIdentity(BaseModel):
    """The account's worker (service partner) profile, managed on workers.html."""

    id: UUID
    headline: str
    availability: Literal["available", "busy", "offline"]
    location_missing: bool = False


class IdentitiesResponse(BaseModel):
    """Everything this auth identity can act as: customer, expert, and/or company admin."""

    user: UserResponse
    expert_profile: ExpertProfileSummary | None
    companies: list[CompanyMembership]
    worker_profile: WorkerIdentity | None = None


class DomainOtpSendRequest(BaseModel):
    organization_id: UUID
    email: EmailStr


class DomainOtpVerifyRequest(BaseModel):
    organization_id: UUID
    email: EmailStr
    code: str = Field(min_length=6, max_length=6)


class InterestRequest(BaseModel):
    interest: str = Field(min_length=1, max_length=120)


class InterestsResponse(BaseModel):
    interests: list[str]


class LookingRequest(BaseModel):
    """Turn the customer's 'looking for help' switch on (with a new need) or off."""

    looking: bool
    need: str | None = Field(default=None, max_length=120)

    @model_validator(mode="after")
    def _need_when_looking(self) -> "LookingRequest":
        self.need = (self.need or "").strip() or None
        if self.looking and self.need is None:
            raise ValueError("Tell us what you need help with now")
        return self


# ---------- WhatsApp sign-in on RightConnect's own server (migration 052) ----------


def _mobile(value: str) -> str:
    digits = re.sub(r"\D", "", value or "")
    if len(digits) == 12 and digits.startswith("91"):
        digits = digits[2:]
    elif len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]
    if not re.fullmatch(r"[6-9][0-9]{9}", digits):
        raise ValueError("Enter your 10-digit WhatsApp number (starts with 6, 7, 8 or 9).")
    return digits


class WhatsAppCodeRequest(BaseModel):
    """`login` signs in (no token needed); `verify` links the number to the signed-in account."""
    model_config = {"extra": "forbid"}
    mobile: str = Field(max_length=20)
    purpose: Literal["login", "verify"] = "login"

    @field_validator("mobile")
    @classmethod
    def _check_mobile(cls, value: str) -> str:
        return _mobile(value)


class WhatsAppVerifyRequest(WhatsAppCodeRequest):
    code: str = Field(pattern=r"^[0-9]{6}$")


class RefreshRequest(BaseModel):
    model_config = {"extra": "forbid"}
    refresh_token: str = Field(min_length=20, max_length=200)


class SessionUser(BaseModel):
    id: UUID
    phone: str
    phone_confirmed_at: datetime
    email: str = ""


class SessionResponse(BaseModel):
    """Same shape as the browser's Supabase session, so pages read it the same way."""
    access_token: str
    refresh_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int
    expires_at: int
    user: SessionUser


class LinkedMobileResponse(BaseModel):
    mobile: str | None = None
