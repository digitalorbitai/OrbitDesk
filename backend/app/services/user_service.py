"""Clinic user administration using Supabase Auth Admin + profiles."""

from __future__ import annotations

import secrets
import string
from http import HTTPStatus
from typing import Any

from app.core.constants import TEMPORARY_PASSWORD_LENGTH
from app.core.errors import ApiError
from app.core.error_messages import ErrorMessage
from app.domain.enums import AuditEventType, StaffRole
from app.repositories.user_repository import UserRepository
from app.schemas.users import ClinicUser, CreateClinicUserRequest, UpdateClinicUserRequest
from app.services.audit_service import record_audit_event


def generate_temporary_password() -> str:
    """Generate a one-time password satisfying the forced-change policy."""
    groups = [string.ascii_lowercase, string.ascii_uppercase, string.digits, "!@#$%^&*()-_=+"]
    chars = [secrets.choice(group) for group in groups]
    alphabet = "".join(groups)
    chars.extend(secrets.choice(alphabet) for _ in range(TEMPORARY_PASSWORD_LENGTH - len(chars)))
    secrets.SystemRandom().shuffle(chars)
    return "".join(chars)


def _auth_user_id(result: Any) -> str | None:
    user = getattr(result, "user", None) or (result.get("user") if isinstance(result, dict) else None)
    user_id = getattr(user, "id", None) or (user.get("id") if isinstance(user, dict) else None)
    return str(user_id) if user_id else None


def list_users(repository: UserRepository) -> list[ClinicUser]:
    return [ClinicUser.model_validate(row) for row in repository.list_clinic_users()]


def create_user(
    service_client: Any,
    repository: UserRepository,
    actor_id: str,
    actor_email: str | None,
    body: CreateClinicUserRequest,
) -> tuple[ClinicUser, str]:
    if repository.get_profile_by_email(body.email) is not None:
        raise ApiError(HTTPStatus.CONFLICT, ErrorMessage.USER_ALREADY_EXISTS)
    temporary_password = generate_temporary_password()
    try:
        result = service_client.auth.admin.create_user({
            "email": body.email,
            "password": temporary_password,
            "email_confirm": True,
            "user_metadata": {"full_name": body.full_name},
        })
    except Exception as exc:  # noqa: BLE001
        message = str(exc).lower()
        if "already" in message or "exists" in message or "registered" in message:
            raise ApiError(HTTPStatus.CONFLICT, ErrorMessage.USER_ALREADY_EXISTS) from exc
        raise ApiError(HTTPStatus.INTERNAL_SERVER_ERROR, ErrorMessage.USER_MANAGEMENT_FAILED) from exc
    user_id = _auth_user_id(result)
    if not user_id:
        raise ApiError(HTTPStatus.INTERNAL_SERVER_ERROR, ErrorMessage.USER_MANAGEMENT_FAILED)
    try:
        row = repository.insert_clinic_profile({
            "id": user_id,
            "email": body.email,
            "full_name": body.full_name.strip(),
            "role": body.role.value,
            "is_active": True,
            "must_change_password": True,
            "is_internal_super_admin": False,
        })
    except Exception as exc:
        # Roll back the Auth user so a failed profile insert cannot leave an
        # orphan account that can authenticate but has no clinic profile.
        try:
            service_client.auth.admin.delete_user(user_id)
        except Exception:  # noqa: BLE001
            pass
        raise ApiError(HTTPStatus.INTERNAL_SERVER_ERROR, ErrorMessage.USER_MANAGEMENT_FAILED) from exc
    record_audit_event(
        AuditEventType.USER_CREATED, actor_id=actor_id, actor_email=actor_email,
        target_user_id=user_id, metadata={"role": body.role.value, "email": body.email},
        repository=repository,
    )
    record_audit_event(
        AuditEventType.TEMPORARY_PASSWORD_ISSUED, actor_id=actor_id, actor_email=actor_email,
        target_user_id=user_id, metadata={"reason": "user_created"}, repository=repository,
    )
    return ClinicUser.model_validate(row), temporary_password


def update_user(
    repository: UserRepository,
    actor_id: str,
    actor_email: str | None,
    user_id: str,
    body: UpdateClinicUserRequest,
) -> ClinicUser:
    existing = repository.get_clinic_user(user_id)
    if existing is None:
        raise ApiError(HTTPStatus.NOT_FOUND, ErrorMessage.USER_NOT_FOUND)
    changes = body.model_dump(exclude_unset=True, mode="json")
    if not changes:
        return ClinicUser.model_validate(existing)
    if str(actor_id) == str(user_id) and changes.get("is_active") is False:
        raise ApiError(HTTPStatus.UNPROCESSABLE_ENTITY, ErrorMessage.SELF_DEACTIVATION_FORBIDDEN)

    # Keep at least one active clinic admin. The internal super-admin is not a
    # substitute for clinic administration.
    losing_admin = existing.get("role") == StaffRole.OFFICE_ADMIN and existing.get("is_active", True) and (
        changes.get("role") == StaffRole.FRONT_DESK.value or changes.get("is_active") is False
    )
    if losing_admin:
        active_admins = [
            row for row in repository.list_clinic_users()
            if row.get("role") == StaffRole.OFFICE_ADMIN and row.get("is_active", True)
        ]
        if len(active_admins) <= 1:
            raise ApiError(HTTPStatus.UNPROCESSABLE_ENTITY, ErrorMessage.LAST_ADMIN_REQUIRED)

    row = repository.update_clinic_profile(user_id, changes)
    if row is None:
        raise ApiError(HTTPStatus.NOT_FOUND, ErrorMessage.USER_NOT_FOUND)
    event = AuditEventType.USER_UPDATED
    if changes.get("is_active") is False:
        event = AuditEventType.USER_INACTIVATED
    elif changes.get("is_active") is True and existing.get("is_active") is False:
        event = AuditEventType.USER_REACTIVATED
    record_audit_event(
        event, actor_id=actor_id, actor_email=actor_email, target_user_id=user_id,
        metadata={"changes": changes}, repository=repository,
    )
    return ClinicUser.model_validate(row)


def issue_temporary_password(
    service_client: Any,
    repository: UserRepository,
    actor_id: str,
    actor_email: str | None,
    user_id: str,
) -> tuple[ClinicUser, str]:
    existing = repository.get_clinic_user(user_id)
    if existing is None:
        raise ApiError(HTTPStatus.NOT_FOUND, ErrorMessage.USER_NOT_FOUND)
    temporary_password = generate_temporary_password()
    try:
        service_client.auth.admin.update_user_by_id(user_id, {"password": temporary_password})
    except Exception as exc:  # noqa: BLE001
        raise ApiError(HTTPStatus.INTERNAL_SERVER_ERROR, ErrorMessage.USER_MANAGEMENT_FAILED) from exc
    row = repository.update_clinic_profile(user_id, {"must_change_password": True}) or existing
    record_audit_event(
        AuditEventType.TEMPORARY_PASSWORD_ISSUED, actor_id=actor_id, actor_email=actor_email,
        target_user_id=user_id, metadata={"reason": "admin_issued"}, repository=repository,
    )
    return ClinicUser.model_validate(row), temporary_password
