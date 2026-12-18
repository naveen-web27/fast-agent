"""RightOffers app notification shapes. Classes are defined before they are used (see tests/test_schema_order.py)."""
from datetime import date

from pydantic import BaseModel, Field


class DigestRunOut(BaseModel):
    run_date: date
    districts: int
    offers: int


class PushStatus(BaseModel):
    configured: bool
    problem: str | None = None
    digest_hour_ist: int
    open_url: str
    recent_digests: list[DigestRunOut]


class BroadcastInput(BaseModel):
    title: str = Field(max_length=200)
    body: str = Field(max_length=1000)
    # Optional: only phones whose area is in this PIN code's district (first 3 digits); empty = everyone.
    pincode: str | None = Field(default=None, max_length=10)


class BroadcastResult(BaseModel):
    topic: str
