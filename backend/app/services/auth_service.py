"""Staff authentication against Supabase Auth, plus the staff-profile check."""

from __future__ import annotations

import logging
from http import HTTPStatus
from typing import Any

from app.core.errors import ApiError
from app.core.error_messages import ErrorMessage
from app.repositories.dashboard_repository import DashboardRepository
from app.schemas.auth import SessionResponse, StaffProfile

logger = logging.getLogger(__name__)


def _to_session(auth_session: Any, profile: dict) -> SessionResponse:
    return SessionResponse(
        access_token=auth_session.access_token,
        refresh_token=auth_session.refresh_token,
        expires_at=getattr(auth_session, "expires_at", None),
        profile=StaffProfile.model_validate(profile),
    )


def _require_profile(client: Any, user_id: str) -> dict:
    """Only users with a staff profile may use the dashboard."""
    profile = DashboardRepository(client).get_staff_profile(user_id)
    if profile is None:
        raise ApiError(HTTPStatus.FORBIDDEN, ErrorMessage.NO_STAFF_PROFILE)
    return profile


def login(client: Any, email: str, password: str) -> SessionResponse:
    try:
        result = client.auth.sign_in_with_password({"email": email, "password": password})
    except Exception as exc:  # noqa: BLE001 - never reveal which part failed
        logger.info("Login rejected: %s", type(exc).__name__)
        raise ApiError(HTTPStatus.UNAUTHORIZED, ErrorMessage.LOGIN_FAILED) from exc
    if result.session is None or result.user is None:
        raise ApiError(HTTPStatus.UNAUTHORIZED, ErrorMessage.LOGIN_FAILED)

    # Reads below run as the signed-in user so row-level security applies.
    client.postgrest.auth(result.session.access_token)
    try:
        profile = _require_profile(client, result.user.id)
    except ApiError:
        client.auth.sign_out()
        raise
    return _to_session(result.session, profile)


def refresh(client: Any, refresh_token: str) -> SessionResponse:
    try:
        result = client.auth.refresh_session(refresh_token)
    except Exception as exc:  # noqa: BLE001
        raise ApiError(HTTPStatus.UNAUTHORIZED, ErrorMessage.SESSION_INVALID) from exc
    if result.session is None or result.user is None:
        raise ApiError(HTTPStatus.UNAUTHORIZED, ErrorMessage.SESSION_INVALID)

    client.postgrest.auth(result.session.access_token)
    return _to_session(result.session, _require_profile(client, result.user.id))


def authenticate(client: Any, access_token: str) -> tuple[str, dict]:
    """Validate a bearer token and return (user_id, staff profile)."""
    try:
        user = client.auth.get_user(access_token).user
    except Exception as exc:  # noqa: BLE001
        raise ApiError(HTTPStatus.UNAUTHORIZED, ErrorMessage.SESSION_INVALID) from exc
    if user is None:
        raise ApiError(HTTPStatus.UNAUTHORIZED, ErrorMessage.SESSION_INVALID)
    return user.id, _require_profile(client, user.id)


def logout(client: Any) -> None:
    try:
        client.auth.sign_out()
    except Exception:  # noqa: BLE001 - signing out is best effort
        logger.info("Sign-out call failed; token will expire on its own")
