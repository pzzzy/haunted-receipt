from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, EmailStr, Field, field_validator


ScareLevel = Literal["NO SCARES", "Light", "Medium", "High", "INSANE"]
IntakeSource = Literal["kiosk", "self"]


class IntakeRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    age: int = Field(ge=1, le=120)
    email: EmailStr
    zip_code: str = Field(min_length=3, max_length=16)
    favorite_costume: str = Field(min_length=1, max_length=120)
    scare_level: ScareLevel = "Medium"
    photo_data_url: str = Field(min_length=100)
    marketing_consent: bool = True
    station: str | None = Field(default=None, max_length=80)
    source: IntakeSource = "kiosk"
    print_receipt: bool = True
    force_mock_ai: bool = False

    @field_validator("name", "favorite_costume", "zip_code")
    @classmethod
    def strip_text(cls, value: str) -> str:
        return " ".join(value.strip().split())

    @field_validator("photo_data_url")
    @classmethod
    def validate_photo(cls, value: str) -> str:
        if not value.startswith(("data:image/jpeg;base64,", "data:image/png;base64,", "data:image/webp;base64,")):
            raise ValueError("photo must be a jpeg, png, or webp data URL")
        return value


class IntakeSummary(BaseModel):
    id: str
    created_at: str
    name: str
    age: int
    email: str
    zip_code: str
    favorite_costume: str
    scare_level: str
    hunt_level: str
    ticket_code: str
    ai_status: str
    print_status: str
    source: str = "kiosk"
    checkpoint_status: str = "pending"
    house_status: str = "registered"
    checked_in_at: str | None = None
    checked_out_at: str | None = None
    time_inside_seconds: int | None = None
    staff_notes: str = ""
    hunt_passed: int = 0
    hunt_total: int = 0
    prize_eligible: bool = False
    prize_awarded_at: str | None = None


class IntakeResponse(BaseModel):
    id: str
    ticket_code: str
    haunt_title: str
    scare_level: str
    hunt_level: str
    hunt_items: list[dict]
    hunt_url: str
    ai_status: str
    ai_error: str | None
    print_status: str
    print_message: str | None
    source: str
    checkpoint_status: str
    house_status: str
    checked_in_at: str | None = None
    checked_out_at: str | None = None
    time_inside_seconds: int | None = None
    staff_notes: str = ""
    hunt_passed: int = 0
    hunt_total: int = 0
    prize_eligible: bool = False
    prize_awarded_at: str | None = None
    processing_complete: bool
    generated_photo_url: str
    dithered_photo_url: str
    receipt_url: str
    receipt_image: str


class ProofRequest(BaseModel):
    photo_data_url: str = Field(min_length=100)
    item_index: int | None = Field(default=None, ge=1)

    @field_validator("photo_data_url")
    @classmethod
    def validate_photo(cls, value: str) -> str:
        if not value.startswith(("data:image/jpeg;base64,", "data:image/png;base64,", "data:image/webp;base64,")):
            raise ValueError("photo must be a jpeg, png, or webp data URL")
        return value


class ProofResponse(BaseModel):
    status: str
    passed: bool
    confidence: int
    message: str
    item_title: str


class StaffUpdateRequest(BaseModel):
    scare_level: ScareLevel | None = None
    staff_notes: str | None = Field(default=None, max_length=2000)
    prize_awarded: bool | None = None
