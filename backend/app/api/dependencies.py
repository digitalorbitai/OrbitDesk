"""Shared FastAPI dependencies: per-request Supabase client and staff authentication."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from http import HTTPStatus
from typing import Annotated, Any

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.database import create_user_client, get_service_client
from app.core.error_messages import ErrorMessage
from app.core.errors import ApiError
from app.domain.enums import StaffRole
from app.repositories.dashboard_repository import DashboardRepository
from app.repositories.user_repository import UserRepository
from app.schemas.auth import StaffProfile
from app.services import auth_service

UserClientFactory = Callable[[str | None], Any]

bearer_scheme = HTTPBearer(
    auto_error=False,
    description="Supabase access token returned by `POST /api/v1/auth/login`.",
)


def get_user_client_factory() -> UserClientFactory:
    """Returns the factory that builds a Supabase client (optionally as a user).
    Tests override this with a fake."""
    return create_user_client


@dataclass(frozen=True)
class StaffContext:
    user_id: str
    profile: StaffProfile
    client: Any


def get_authenticated_context(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    client_factory: Annotated[UserClientFactory, Depends(get_user_client_factory)],
) -> StaffContext:
    """Authenticate the bearer token and require a staff profile."""
    if credentials is None or not credentials.credentials:
        raise ApiError(HTTPStatus.UNAUTHORIZED, ErrorMessage.NOT_AUTHENTICATED)
    client = client_factory(credentials.credentials)
    user_id, profile = auth_service.authenticate(client, credentials.credentials)
    return StaffContext(user_id=user_id, profile=StaffProfile.model_validate(profile), client=client)


def get_staff_context(
    staff: Annotated[StaffContext, Depends(get_authenticated_context)],
) -> StaffContext:
    """Dashboard context; temporary-password users must change it first."""
    if staff.profile.must_change_password:
        raise ApiError(HTTPStatus.FORBIDDEN, ErrorMessage.PASSWORD_CHANGE_REQUIRED)
    return staff


def get_dashboard_repository(
    staff: Annotated[StaffContext, Depends(get_staff_context)],
) -> DashboardRepository:
    return DashboardRepository(staff.client)


def get_office_admin_repository(
    staff: Annotated[StaffContext, Depends(get_staff_context)],
) -> DashboardRepository:
    """Repository for the views only the office admin may use.

    The admin page hides these from front-desk staff, but that is only a
    convenience: this check is what keeps the data private, because the
    database policies treat every staff profile alike.
    """
    if not staff.profile.is_internal_super_admin and staff.profile.role != StaffRole.OFFICE_ADMIN:
        raise ApiError(HTTPStatus.FORBIDDEN, ErrorMessage.OFFICE_ADMIN_REQUIRED)
    return DashboardRepository(staff.client)


def get_service_client_dependency() -> Any:
    """Server-side service-role client; tests override this dependency."""
    return get_service_client()


def get_user_repository(
    service_client: Annotated[Any, Depends(get_service_client_dependency)],
) -> UserRepository:
    return UserRepository(service_client)


def get_clinic_admin_context(
    staff: Annotated[StaffContext, Depends(get_staff_context)],
) -> StaffContext:
    """Clinic Office_Admin or internal super-admin may administer clinic users."""
    if not staff.profile.is_internal_super_admin and staff.profile.role != StaffRole.OFFICE_ADMIN:
        raise ApiError(HTTPStatus.FORBIDDEN, ErrorMessage.OFFICE_ADMIN_REQUIRED)
    return staff


def get_super_admin_context(
    staff: Annotated[StaffContext, Depends(get_staff_context)],
) -> StaffContext:
    if not staff.profile.is_internal_super_admin:
        raise ApiError(HTTPStatus.FORBIDDEN, ErrorMessage.SUPER_ADMIN_REQUIRED)
    return staff
