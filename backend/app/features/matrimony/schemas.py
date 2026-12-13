"""Validation models for the marriage bureau (Thirumana Thagaval Maiyam)."""
from datetime import date, datetime, time
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from app.features.leads.parsing import clean_phone
from app.features.porutham.report import stars_for_rasi

Gender = Literal["bride", "groom"]
Status = Literal["pending", "active", "on_hold", "engaged", "married", "rejected"]
Dosham = Literal["yes", "no", "unknown"]
DoshamSource = Literal["family", "computed"]
MaritalStatus = Literal["never_married", "divorced", "widowed", "awaiting_divorce"]
Employment = Literal["government", "private", "business", "self_employed", "abroad", "not_working"]
FamilyType = Literal["nuclear", "joint"]
PhotoKind = Literal["photo", "horoscope"]
Stage = Literal["suggested", "shared", "talking", "ponnu_paarthal", "nichayam", "married", "dropped"]
MedicalPref = Literal["required", "preferred", "not_needed"]
BloodGroup = Literal["A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"]
MedicalTest = Literal["hiv", "hbsag", "hcv", "vdrl", "thalassemia", "sickle_cell", "haemoglobin", "blood_sugar", "thyroid",
                      "kidney", "liver", "semen", "amh", "pcod"]
MedicalResult = Literal["normal", "abnormal"]
# Tests that apply to one side only; the rest apply to both.
GENDER_TESTS = {"semen": "groom", "amh": "bride", "pcod": "bride"}

TEXT_FIELDS = (
    "birth_place", "birth_timezone", "religion", "caste", "sub_caste", "gothram", "kula_deivam", "mother_tongue", "education",
    "occupation", "work_location", "native_place", "city", "district", "state", "country", "father_name", "father_occupation",
    "mother_name", "mother_occupation", "siblings", "assets", "contact_name", "contact_relation", "whatsapp", "email", "about",
    "expectations", "pref_castes", "pref_locations",
)
OPTIONAL_VALUES = ("birth_time", "birth_latitude", "birth_longitude", "rasi", "nakshatra", "pada", "lagnam", "height_cm",
                   "employment_type", "monthly_income", "family_type", "pref_age_min", "pref_age_max", "medical_check_pref",
                   "blood_group")


def _blank_to_none(value):
    if isinstance(value, str):
        value = value.strip()
        return value or None
    return value


def _valid_timezone(value: str | None) -> str | None:
    if value is None:
        return value
    try:
        ZoneInfo(value)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise ValueError("Choose a valid timezone, e.g. Asia/Kolkata") from exc
    return value


class ProfileFields(BaseModel):
    """Everything a family (or the broker) can fill in. Star details are zero-based indices, like the porutham API."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    birth_time: time | None = None
    birth_place: str | None = Field(default=None, max_length=160)
    birth_latitude: float | None = Field(default=None, ge=-90, le=90, allow_inf_nan=False)
    birth_longitude: float | None = Field(default=None, ge=-180, le=180, allow_inf_nan=False)
    birth_timezone: str | None = Field(default=None, max_length=64)
    rasi: int | None = Field(default=None, ge=0, le=11)
    nakshatra: int | None = Field(default=None, ge=0, le=26)
    pada: int | None = Field(default=None, ge=1, le=4)
    lagnam: int | None = Field(default=None, ge=0, le=11)
    chevvai_dosham: Dosham = "unknown"
    rahu_ketu_dosham: Dosham = "unknown"
    height_cm: int | None = Field(default=None, ge=120, le=220)
    marital_status: MaritalStatus = "never_married"
    religion: str | None = Field(default=None, max_length=60)
    caste: str | None = Field(default=None, max_length=80)
    sub_caste: str | None = Field(default=None, max_length=80)
    gothram: str | None = Field(default=None, max_length=80)
    kula_deivam: str | None = Field(default=None, max_length=120)
    mother_tongue: str | None = Field(default=None, max_length=40)
    education: str | None = Field(default=None, max_length=160)
    occupation: str | None = Field(default=None, max_length=160)
    employment_type: Employment | None = None
    monthly_income: int | None = Field(default=None, ge=0, le=100_000_000)
    work_location: str | None = Field(default=None, max_length=120)
    native_place: str | None = Field(default=None, max_length=120)
    city: str | None = Field(default=None, max_length=100)
    district: str | None = Field(default=None, max_length=100)
    state: str | None = Field(default=None, max_length=100)
    country: str | None = Field(default=None, max_length=100)
    father_name: str | None = Field(default=None, max_length=120)
    father_occupation: str | None = Field(default=None, max_length=120)
    mother_name: str | None = Field(default=None, max_length=120)
    mother_occupation: str | None = Field(default=None, max_length=120)
    siblings: str | None = Field(default=None, max_length=500)
    family_type: FamilyType | None = None
    assets: str | None = Field(default=None, max_length=1000)
    contact_name: str | None = Field(default=None, max_length=120)
    contact_relation: str | None = Field(default=None, max_length=60)
    whatsapp: str | None = Field(default=None, max_length=30)
    email: str | None = Field(default=None, max_length=160)
    about: str | None = Field(default=None, max_length=2000)
    expectations: str | None = Field(default=None, max_length=2000)
    pref_age_min: int | None = Field(default=None, ge=18, le=80)
    pref_age_max: int | None = Field(default=None, ge=18, le=80)
    pref_castes: str | None = Field(default=None, max_length=300)
    pref_locations: str | None = Field(default=None, max_length=300)
    medical_check_pref: MedicalPref | None = None
    blood_group: BloodGroup | None = None

    @field_validator(*TEXT_FIELDS, *OPTIONAL_VALUES, mode="before")
    @classmethod
    def _blank(cls, value):
        return _blank_to_none(value)

    @field_validator("whatsapp")
    @classmethod
    def _whatsapp(cls, value: str | None) -> str | None:
        return clean_phone(value) if value else None

    @field_validator("birth_time")
    @classmethod
    def _local_time(cls, value: time | None) -> time | None:
        if value is not None and value.tzinfo is not None:
            raise ValueError("Enter local birth time without a UTC offset")
        return value.replace(microsecond=0) if value else value

    @field_validator("birth_timezone")
    @classmethod
    def _timezone(cls, value: str | None) -> str | None:
        return _valid_timezone(value)

    @model_validator(mode="after")
    def _consistent(self):
        if self.nakshatra is not None and self.rasi is not None and self.nakshatra not in stars_for_rasi(self.rasi):
            raise ValueError("This natchathiram does not fall in the chosen rasi.")
        if (self.birth_latitude is None) != (self.birth_longitude is None):
            raise ValueError("Enter both latitude and longitude of the birth place.")
        if self.pref_age_min and self.pref_age_max and self.pref_age_min > self.pref_age_max:
            raise ValueError("Expected minimum age is more than the maximum age.")
        return self


class PersonCore(ProfileFields):
    gender: Gender
    full_name: str = Field(min_length=2, max_length=120)
    date_of_birth: date
    phone: str = Field(min_length=6, max_length=30)

    @field_validator("date_of_birth")
    @classmethod
    def _adult(cls, value: date) -> date:
        today = date.today()
        if value.year < 1940 or value > date(today.year - 18, today.month, min(today.day, 28)):
            raise ValueError("Date of birth must be a real date and at least 18 years ago.")
        return value

    @field_validator("phone")
    @classmethod
    def _phone(cls, value: str) -> str:
        return clean_phone(value)


class AdminFields(PersonCore):
    admin_notes: str | None = Field(default=None, max_length=4000)
    registration_fee: int | None = Field(default=None, ge=0, le=10_000_000)
    fee_paid: bool = False
    # Entered by the bureau from the lab reports.
    medical_tested_on: date | None = None
    medical_lab: str | None = Field(default=None, max_length=160)
    medical_results: dict[MedicalTest, MedicalResult] = Field(default_factory=dict)
    medical_notes: str | None = Field(default=None, max_length=2000)

    @field_validator("admin_notes", "registration_fee", "medical_tested_on", "medical_lab", "medical_notes", mode="before")
    @classmethod
    def _blank_admin(cls, value):
        return _blank_to_none(value)

    @field_validator("medical_tested_on")
    @classmethod
    def _tested_on(cls, value: date | None) -> date | None:
        if value is not None and not date(2000, 1, 1) <= value <= date.today():
            raise ValueError("Medical test date must be a real date, not in the future.")
        return value

    @model_validator(mode="after")
    def _medical_for_gender(self):
        wrong = [test for test in self.medical_results if GENDER_TESTS.get(test, self.gender) != self.gender]
        if wrong:
            raise ValueError(f"These medical tests don't apply to a {self.gender}: {', '.join(wrong)}")
        return self


class ProfileCreate(AdminFields):
    status: Status = "active"


class ProfileUpdate(AdminFields):
    """Admin edit: the whole form is sent back, so every field is replaced."""


class Application(PersonCore):
    """Public form filled by the family, the bride or the groom. Starts as `pending` until the bureau verifies it."""

    consent: bool
    # Hidden field real people never fill; bots that fill every input are ignored.
    website: str | None = Field(default=None, max_length=200)

    @field_validator("consent")
    @classmethod
    def _consent(cls, value: bool) -> bool:
        if not value:
            raise ValueError("Please agree that the bureau may share this profile with matching families.")
        return value


class ApplicationReceipt(BaseModel):
    id: UUID
    code: str
    upload_token: str


class PhotoUpload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: PhotoKind = "photo"
    # Base64 JPEG/WebP/PNG, already resized in the browser.
    data: str = Field(min_length=100, max_length=700_000)
    thumb: str | None = Field(default=None, max_length=60_000)


class PublicPhotoUpload(PhotoUpload):
    upload_token: str = Field(min_length=20, max_length=100)


class PhotoOut(BaseModel):
    id: UUID
    kind: PhotoKind
    position: int


class DocumentOut(BaseModel):
    id: UUID
    file_name: str
    content_type: str
    size_bytes: int
    created_at: datetime


class StatusChange(BaseModel):
    status: Status
    note: str | None = Field(default=None, max_length=1000)


class ProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    code: str
    profile_no: int
    gender: Gender
    status: Status
    source: str
    full_name: str
    date_of_birth: date
    age: int
    birth_time: time | None
    birth_place: str | None
    birth_latitude: float | None
    birth_longitude: float | None
    birth_timezone: str | None
    rasi: int | None
    nakshatra: int | None
    pada: int | None
    lagnam: int | None
    horoscope_source: str | None
    horoscope_mismatch: bool
    chevvai_dosham: Dosham
    rahu_ketu_dosham: Dosham
    chevvai_source: DoshamSource | None
    rahu_ketu_source: DoshamSource | None
    height_cm: int | None
    marital_status: MaritalStatus
    religion: str | None
    caste: str | None
    sub_caste: str | None
    gothram: str | None
    kula_deivam: str | None
    mother_tongue: str | None
    education: str | None
    occupation: str | None
    employment_type: Employment | None
    monthly_income: int | None
    work_location: str | None
    native_place: str | None
    city: str | None
    district: str | None
    state: str | None
    country: str | None
    father_name: str | None
    father_occupation: str | None
    mother_name: str | None
    mother_occupation: str | None
    siblings: str | None
    family_type: FamilyType | None
    assets: str | None
    contact_name: str | None
    contact_relation: str | None
    phone: str
    whatsapp: str | None
    email: str | None
    about: str | None
    expectations: str | None
    pref_age_min: int | None
    pref_age_max: int | None
    pref_castes: str | None
    pref_locations: str | None
    admin_notes: str | None
    registration_fee: int | None
    fee_paid: bool
    medical_check_pref: MedicalPref | None
    blood_group: BloodGroup | None
    medical_tested_on: date | None
    medical_lab: str | None
    medical_results: dict[str, str]
    medical_notes: str | None
    photos: list[PhotoOut]
    documents: list[DocumentOut]
    reviewed_at: datetime | None
    created_at: datetime
    updated_at: datetime


class PersonInput(BaseModel):
    """One side of a quick check that isn't saved: star details, birth details, or both."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    full_name: str | None = Field(default=None, max_length=120)
    date_of_birth: date | None = None
    birth_time: time | None = None
    birth_latitude: float | None = Field(default=None, ge=-90, le=90, allow_inf_nan=False)
    birth_longitude: float | None = Field(default=None, ge=-180, le=180, allow_inf_nan=False)
    birth_timezone: str | None = Field(default="Asia/Kolkata", max_length=64)
    rasi: int | None = Field(default=None, ge=0, le=11)
    nakshatra: int | None = Field(default=None, ge=0, le=26)

    @field_validator("full_name", "birth_time", "birth_latitude", "birth_longitude", "rasi", "nakshatra", "date_of_birth", mode="before")
    @classmethod
    def _blank(cls, value):
        return _blank_to_none(value)

    @field_validator("birth_timezone")
    @classmethod
    def _timezone(cls, value: str | None) -> str | None:
        return _valid_timezone(value)

    @model_validator(mode="after")
    def _enough(self):
        if self.nakshatra is not None and self.rasi is not None and self.nakshatra not in stars_for_rasi(self.rasi):
            raise ValueError("This natchathiram does not fall in the chosen rasi.")
        if self.nakshatra is None and not (self.date_of_birth and self.birth_time and self.birth_latitude is not None):
            raise ValueError("Choose the natchathiram and rasi, or enter date, time and place of birth.")
        return self


class QuickMatch(BaseModel):
    bride: PersonInput
    groom: PersonInput
    language: Literal["ta", "en"] = "ta"


class ProposalCreate(BaseModel):
    bride_id: UUID
    groom_id: UUID
    note: str | None = Field(default=None, max_length=2000)


class ProposalUpdate(BaseModel):
    stage: Stage | None = None
    note: str | None = Field(default=None, max_length=2000)


class ProposalOut(BaseModel):
    id: UUID
    bride_id: UUID
    groom_id: UUID
    stage: Stage
    score: int | None
    note: str | None
    created_at: datetime
    updated_at: datetime


SHORTLIST_LIMIT = 20
ShareStatus = Literal["active", "expired", "revoked", "view_limit"]


class ShareCreate(BaseModel):
    profile_ids: list[UUID] = Field(min_length=1, max_length=SHORTLIST_LIMIT)
    days: int = Field(default=30, ge=1, le=90)
    view_limit: int | None = Field(default=None, ge=1, le=10_000)


class ShortlistIds(BaseModel):
    profile_ids: list[UUID] = Field(min_length=1, max_length=SHORTLIST_LIMIT)


class ShareItemOut(BaseModel):
    profile_id: UUID
    code: str
    full_name: str
    revoked: bool
    ref: str


class ShareOut(BaseModel):
    id: UUID
    status: ShareStatus
    created_at: datetime
    expires_at: datetime
    view_limit: int | None
    view_count: int
    last_viewed_at: datetime | None
    items: list[ShareItemOut]


class ShareCreated(ShareOut):
    token: str
    link: str


class SharedPhoto(BaseModel):
    id: UUID
    kind: PhotoKind


class SharedProfile(BaseModel):
    """Only the fields a customer may see. Contact details, birth place, addresses, medical notes and report files are
    never included."""
    profile_id: UUID
    code: str
    full_name: str
    age: int | None
    gender: Gender
    height_cm: int | None
    marital_status: MaritalStatus
    religion: str | None
    caste: str | None
    sub_caste: str | None
    mother_tongue: str | None
    education: str | None
    occupation: str | None
    employment_type: str | None
    father_name: str | None
    father_occupation: str | None
    mother_name: str | None
    mother_occupation: str | None
    family_type: str | None
    district: str | None
    state: str | None
    country: str | None
    rasi: int | None
    nakshatra: int | None
    pada: int | None
    lagnam: int | None
    chevvai_dosham: Dosham
    rahu_ketu_dosham: Dosham
    medical_check_pref: MedicalPref | None
    blood_group: BloodGroup | None
    medical_tested_on: date | None
    medical_results: dict[str, str]
    photos: list[SharedPhoto]
    share_ref: str


class PublicShare(BaseModel):
    share_id: UUID
    expires_at: datetime
    profiles: list[SharedProfile]
