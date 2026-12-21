"""Authentication request/response models."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class LoginRequest(BaseModel):
    email: str = Field(description="Staff member's email address.", examples=["staff_001@example.com"])
    password: str = Field(description="Staff member's password.", repr=False)


class RefreshRequest(BaseModel):
    refresh_token: str = Field(description="Refresh token returned by login or a previous refresh.", repr=False)


class StaffProfile(BaseModel):
    """The signed-in staff member."""

    model_config = ConfigDict(extra="ignore")

    full_name: str | None = Field(default=None, description="Staff member's display name.")
    email: str | None = Field(default=None, description="Staff member's email address.")
    role: str | None = Field(default=None, description="Clinic role: Office_Admin or Front_Desk. Null for the internal super-admin.")
    is_active: bool = Field(default=True, description="Whether the account may sign in.")
    must_change_password: bool = Field(default=False, description="Whether a temporary password must be changed before using the dashboard.")
    is_internal_super_admin: bool = Field(default=False, description="Internal Digital Orbit super-admin flag; never set for clinic users.")


class SessionResponse(BaseModel):
    """Tokens and profile returned after login or refresh."""

    access_token: str = Field(description="Send as `Authorization: Bearer <access_token>`.", repr=False)
    refresh_token: str = Field(description="Exchange for a new session via `/auth/refresh`.", repr=False)
    expires_at: int | None = Field(
        default=None, description="Access token expiry as a Unix timestamp (seconds, UTC)."
    )
    profile: StaffProfile = Field(description="The authorised staff profile for this account.")
    previous_last_login_at: str | None = Field(
        default=None,
        description=(
            "The staff member's previous sign-in time (ISO 8601), or null on the "
            "first sign-in. Only set by /auth/login, never by /auth/refresh."
        ),
    )
    calls_since_last_login: int = Field(
        default=0,
        description=(
            "Calls that arrived after the previous sign-in (by created_at). 0 when "
            "there was no previous sign-in. Only set by /auth/login."
        ),
    )
