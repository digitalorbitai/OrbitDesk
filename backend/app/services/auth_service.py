"""Staff authentication against Supabase Auth, plus the staff-profile check."""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from http import HTTPStatus
from typing import Any

from app.core.database import get_service_client
from app.core.errors import ApiError
from app.core.error_messages import ErrorMessage
from app.core.constants import PASSWORD_MIN_LENGTH
from app.domain.enums import AuditEventType
from app.repositories.dashboard_repository import DashboardRepository
from app.repositories.user_repository import UserRepository
from app.services.audit_service import record_audit_event
from app.services.login_geo import RequestContext, evaluate_login_geo
from app.schemas.auth import SessionResponse, StaffProfile

logger = logging.getLogger(__name__)


def _to_session(
    auth_session: Any,
    profile: dict,
    previous_last_login_at: str | None = None,
    calls_since_last_login: int = 0,
) -> SessionResponse:
    return SessionResponse(
        access_token=auth_session.access_token,
        refresh_token=auth_session.refresh_token,
        expires_at=getattr(auth_session, "expires_at", None),
        profile=StaffProfile.model_validate(profile),
        previous_last_login_at=previous_last_login_at,
        calls_since_last_login=calls_since_last_login,
    )


def _require_profile(client: Any, user_id: str) -> dict:
    """Only users with a staff profile may use the dashboard."""
    profile = DashboardRepository(client).get_staff_profile(user_id)
    if profile is None:
        raise ApiError(HTTPStatus.FORBIDDEN, ErrorMessage.NO_STAFF_PROFILE)
    if profile.get("is_active") is False:
        raise ApiError(HTTPStatus.FORBIDDEN, ErrorMessage.ACCOUNT_INACTIVE)
    return profile


def login(
    client: Any,
    email: str,
    password: str,
    context: RequestContext | None = None,
) -> SessionResponse:
    geo = evaluate_login_geo(context, email)
    geo_metadata = {**geo.metadata, "auth_action": "login"}
    if not geo.allowed:
        record_audit_event(
            AuditEventType.LOGIN_FAILED,
            actor_email=email,
            metadata={**geo_metadata, "failure_reason": "geo_blocked"},
        )
        raise ApiError(HTTPStatus.UNAUTHORIZED, ErrorMessage.LOGIN_FAILED)
    try:
        result = client.auth.sign_in_with_password({"email": email, "password": password})
    except Exception as exc:  # noqa: BLE001 - never reveal which part failed
        logger.info("Login rejected: %s", type(exc).__name__)
        record_audit_event(
            AuditEventType.LOGIN_FAILED,
            actor_email=email,
            metadata={**geo_metadata, "failure_reason": "invalid_credentials"},
        )
        raise ApiError(HTTPStatus.UNAUTHORIZED, ErrorMessage.LOGIN_FAILED) from exc
    if result.session is None or result.user is None:
        record_audit_event(
            AuditEventType.LOGIN_FAILED,
            actor_email=email,
            metadata={**geo_metadata, "failure_reason": "invalid_credentials"},
        )
        raise ApiError(HTTPStatus.UNAUTHORIZED, ErrorMessage.LOGIN_FAILED)

    # Reads below run as the signed-in user so row-level security applies.
    client.postgrest.auth(result.session.access_token)
    try:
        profile = _require_profile(client, result.user.id)
    except ApiError:
        record_audit_event(
            AuditEventType.LOGIN_FAILED,
            actor_id=result.user.id,
            actor_email=email,
            metadata={**geo_metadata, "failure_reason": "no_active_staff_profile"},
        )
        client.auth.sign_out()
        raise

    # "Calls since your last login": read the old stamp BEFORE updating it,
    # or the count will always be 0. Both steps are best-effort — a missing
    # column (migration not run yet) or a failed stamp must never fail a
    # sign-in; the popup is simply skipped.
    previous_last_login_at, calls_since_last_login = _read_login_notice(
        client, result.user.id
    )
    _stamp_last_login_at(result.user.id)
    record_audit_event(
        AuditEventType.LOGIN_SUCCEEDED,
        actor_id=result.user.id,
        actor_email=profile.get("email") or email,
        metadata={
            **geo_metadata,
            "must_change_password": bool(profile.get("must_change_password")),
        },
    )

    return _to_session(
        result.session, profile, previous_last_login_at, calls_since_last_login
    )


def _read_login_notice(client: Any, user_id: str) -> tuple[str | None, int]:
    """Previous sign-in time and how many calls landed since then.

    Returns (None, 0) when there was no previous sign-in (last_login_at is
    NULL), and also when the read fails for any reason.
    """
    repository = DashboardRepository(client)
    try:
        previous = repository.get_last_login_at(user_id)
    except Exception as exc:  # noqa: BLE001 - best effort, see login()
        logger.warning(
            "Could not read last_login_at for %s: %s", user_id, type(exc).__name__
        )
        return None, 0
    if not previous:
        return None, 0
    try:
        since = datetime.fromisoformat(previous)
    except ValueError:
        logger.warning("last_login_at for %s is not a valid timestamp: %r", user_id, previous)
        return None, 0
    try:
        return previous, repository.count_calls_since(since)
    except Exception as exc:  # noqa: BLE001 - best effort, see login()
        logger.warning(
            "Could not count calls since last login for %s: %s",
            user_id,
            type(exc).__name__,
        )
        return previous, 0


def _stamp_last_login_at(user_id: str) -> None:
    """Record this sign-in time on the profile row, best-effort.

    Runs on the service-role client: there is no UPDATE policy on profiles,
    so a signed-in user cannot update their own row.
    """
    try:
        service_repository = DashboardRepository(get_service_client())
    except Exception as exc:  # noqa: BLE001 - best effort, see login()
        logger.warning(
            "Could not open the service client to stamp last_login_at: %s",
            type(exc).__name__,
        )
        return
    try:
        service_repository.update_last_login_at(user_id, datetime.now(timezone.utc))
    except Exception as exc:  # noqa: BLE001 - best effort, see login()
        logger.warning(
            "Could not stamp last_login_at for %s: %s", user_id, type(exc).__name__
        )


def refresh(
    client: Any,
    refresh_token: str,
    context: RequestContext | None = None,
) -> SessionResponse:
    # The account email is not known until Supabase identifies the refresh
    # token. Ontario requests proceed normally. Outside Ontario, only call
    # Supabase when an active travel override could apply; then re-evaluate
    # with the identified email and never return tokens if it does not match.
    initial_geo = evaluate_login_geo(context, None)
    if not initial_geo.allowed and not initial_geo.potentially_override_eligible:
        record_audit_event(
            AuditEventType.LOGIN_FAILED,
            metadata={
                **initial_geo.metadata,
                "auth_action": "refresh",
                "failure_reason": "geo_blocked",
            },
        )
        raise ApiError(HTTPStatus.UNAUTHORIZED, ErrorMessage.SESSION_INVALID)

    try:
        result = client.auth.refresh_session(refresh_token)
    except Exception as exc:  # noqa: BLE001
        record_audit_event(
            AuditEventType.LOGIN_FAILED,
            metadata={
                **initial_geo.metadata,
                "auth_action": "refresh",
                "failure_reason": "invalid_refresh_token",
            },
        )
        raise ApiError(HTTPStatus.UNAUTHORIZED, ErrorMessage.SESSION_INVALID) from exc
    if result.session is None or result.user is None:
        record_audit_event(
            AuditEventType.LOGIN_FAILED,
            metadata={
                **initial_geo.metadata,
                "auth_action": "refresh",
                "failure_reason": "invalid_refresh_token",
            },
        )
        raise ApiError(HTTPStatus.UNAUTHORIZED, ErrorMessage.SESSION_INVALID)

    client.postgrest.auth(result.session.access_token)
    try:
        profile = _require_profile(client, result.user.id)
    except ApiError:
        record_audit_event(
            AuditEventType.LOGIN_FAILED,
            actor_id=result.user.id,
            actor_email=getattr(result.user, "email", None),
            metadata={
                **initial_geo.metadata,
                "auth_action": "refresh",
                "failure_reason": "no_active_staff_profile",
            },
        )
        client.auth.sign_out()
        raise

    email = profile.get("email") or getattr(result.user, "email", None)
    geo = evaluate_login_geo(context, email)
    geo_metadata = {**geo.metadata, "auth_action": "refresh"}
    if not geo.allowed:
        record_audit_event(
            AuditEventType.LOGIN_FAILED,
            actor_id=result.user.id,
            actor_email=email,
            metadata={**geo_metadata, "failure_reason": "geo_blocked"},
        )
        client.auth.sign_out()
        raise ApiError(HTTPStatus.UNAUTHORIZED, ErrorMessage.SESSION_INVALID)

    record_audit_event(
        AuditEventType.LOGIN_SUCCEEDED,
        actor_id=result.user.id,
        actor_email=email,
        metadata=geo_metadata,
    )
    return _to_session(result.session, profile)


def authenticate(client: Any, access_token: str) -> tuple[str, dict]:
    """Validate a bearer token and return (user_id, staff profile)."""
    try:
        user = client.auth.get_user(access_token).user
    except Exception as exc:  # noqa: BLE001
        raise ApiError(HTTPStatus.UNAUTHORIZED, ErrorMessage.SESSION_INVALID) from exc
    if user is None:
        raise ApiError(HTTPStatus.UNAUTHORIZED, ErrorMessage.SESSION_INVALID)
    return user.id, _require_profile(client, user.id)


def logout(client: Any, user_id: str | None = None, email: str | None = None) -> None:
    try:
        client.auth.sign_out()
    except Exception:  # noqa: BLE001 - signing out is best effort
        logger.info("Sign-out call failed; token will expire on its own")
    record_audit_event(AuditEventType.LOGOUT, actor_id=user_id, actor_email=email)


def validate_password_strength(password: str) -> None:
    if (
        len(password) < PASSWORD_MIN_LENGTH
        or not any(c.islower() for c in password)
        or not any(c.isupper() for c in password)
        or not any(c.isdigit() for c in password)
        or not any(not c.isalnum() for c in password)
    ):
        raise ApiError(HTTPStatus.UNPROCESSABLE_ENTITY, ErrorMessage.PASSWORD_TOO_WEAK)


def change_password(
    user_client: Any,
    verification_client: Any,
    user_id: str,
    email: str | None,
    current_password: str,
    new_password: str,
) -> None:
    if not email:
        raise ApiError(HTTPStatus.FORBIDDEN, ErrorMessage.NO_STAFF_PROFILE)
    validate_password_strength(new_password)
    if new_password == current_password:
        raise ApiError(HTTPStatus.UNPROCESSABLE_ENTITY, ErrorMessage.PASSWORD_UNCHANGED)
    try:
        verified = verification_client.auth.sign_in_with_password(
            {"email": email, "password": current_password}
        )
    except Exception as exc:  # noqa: BLE001
        raise ApiError(HTTPStatus.UNAUTHORIZED, ErrorMessage.CURRENT_PASSWORD_INVALID) from exc
    if verified.user is None or str(verified.user.id) != str(user_id):
        raise ApiError(HTTPStatus.UNAUTHORIZED, ErrorMessage.CURRENT_PASSWORD_INVALID)
    try:
        # The bearer-token client has no GoTrue session (only PostgREST auth),
        # so update through the client that just signed in with the current
        # password. Supabase secure password change also requires
        # current_password in the update payload.
        verification_client.auth.update_user(
            {"password": new_password, "current_password": current_password}
        )
    except Exception as exc:  # noqa: BLE001
        raise ApiError(HTTPStatus.INTERNAL_SERVER_ERROR, ErrorMessage.USER_MANAGEMENT_FAILED) from exc
    UserRepository(get_service_client()).update_own_security_flags(
        user_id, {"must_change_password": False}
    )
    record_audit_event(AuditEventType.PASSWORD_CHANGED, actor_id=user_id, actor_email=email)
