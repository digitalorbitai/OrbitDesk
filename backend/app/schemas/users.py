"""User-management and audit-log models."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

EMAIL_PATTERN = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"

from app.domain.enums import StaffRole


class ClinicUser(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: UUID
    email: str | None = Field(default=None, pattern=EMAIL_PATTERN)
    full_name: str | None = None
    role: StaffRole
    is_active: bool = True
    must_change_password: bool = False
    last_login_at: datetime | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None


class CreateClinicUserRequest(BaseModel):
    @field_validator("email", mode="before")
    @classmethod
    def normalize_email(cls, value: object) -> object:
        return value.strip().lower() if isinstance(value, str) else value

    email: str = Field(pattern=EMAIL_PATTERN, max_length=254)
    full_name: str = Field(min_length=1, max_length=120)
    role: StaffRole


class UpdateClinicUserRequest(BaseModel):
    full_name: str | None = Field(default=None, min_length=1, max_length=120)
    role: StaffRole | None = None
    is_active: bool | None = None


class TemporaryPasswordResponse(BaseModel):
    user: ClinicUser
    temporary_password: str = Field(repr=False)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(repr=False)
    new_password: str = Field(repr=False)


class AuditLogEntry(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: UUID
    actor_id: UUID | None = None
    actor_email: str | None = None
    event_type: str
    target_user_id: UUID | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime
