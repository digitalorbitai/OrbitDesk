"""Clinic user administration and internal audit-log endpoints."""

from __future__ import annotations

from http import HTTPStatus
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, status

from app.api.dependencies import (
    StaffContext,
    get_clinic_admin_context,
    get_service_client_dependency,
    get_super_admin_context,
    get_user_repository,
)
from app.api.openapi import error_responses
from app.core.constants import API_V1_PREFIX, USERS_PATH
from app.domain.enums import ApiTag
from app.repositories.user_repository import UserRepository
from app.schemas.users import (
    AuditLogEntry,
    ClinicUser,
    CreateClinicUserRequest,
    TemporaryPasswordResponse,
    UpdateClinicUserRequest,
)
from app.services import user_service

router = APIRouter(prefix=f"{API_V1_PREFIX}{USERS_PATH}", tags=[ApiTag.USERS])
Admin = Annotated[StaffContext, Depends(get_clinic_admin_context)]
SuperAdmin = Annotated[StaffContext, Depends(get_super_admin_context)]
Repository = Annotated[UserRepository, Depends(get_user_repository)]
ServiceClient = Annotated[Any, Depends(get_service_client_dependency)]


@router.get("", response_model=list[ClinicUser], summary="List clinic users",
            description="Office admin only. Internal super-admin profiles are excluded.",
            responses=error_responses(HTTPStatus.FORBIDDEN, HTTPStatus.INTERNAL_SERVER_ERROR))
def list_users(_admin: Admin, repository: Repository) -> list[ClinicUser]:
    return user_service.list_users(repository)


@router.post("", response_model=TemporaryPasswordResponse, status_code=status.HTTP_201_CREATED,
             summary="Create a clinic user with a generated temporary password",
             description="The admin cannot choose the password. It is returned once and must be changed at first login.",
             responses=error_responses(HTTPStatus.CONFLICT, HTTPStatus.FORBIDDEN, HTTPStatus.INTERNAL_SERVER_ERROR))
def create_user(body: CreateClinicUserRequest, admin: Admin, repository: Repository,
                service_client: ServiceClient) -> TemporaryPasswordResponse:
    user, temporary_password = user_service.create_user(
        service_client, repository, admin.user_id, admin.profile.email, body
    )
    return TemporaryPasswordResponse(user=user, temporary_password=temporary_password)


@router.patch("/{user_id}", response_model=ClinicUser, summary="Update a clinic user",
              description="Change name, clinic role, or active status. Internal super-admin profiles are not addressable here.",
              responses=error_responses(HTTPStatus.FORBIDDEN, HTTPStatus.NOT_FOUND, HTTPStatus.UNPROCESSABLE_ENTITY, HTTPStatus.INTERNAL_SERVER_ERROR))
def update_user(user_id: UUID, body: UpdateClinicUserRequest, admin: Admin,
                repository: Repository) -> ClinicUser:
    return user_service.update_user(repository, admin.user_id, admin.profile.email, str(user_id), body)


@router.post("/{user_id}/temporary-password", response_model=TemporaryPasswordResponse,
             summary="Generate a new temporary password",
             description="Generates and returns a temporary password once; the admin cannot choose or directly reset it.",
             responses=error_responses(HTTPStatus.FORBIDDEN, HTTPStatus.NOT_FOUND, HTTPStatus.INTERNAL_SERVER_ERROR))
def temporary_password(user_id: UUID, admin: Admin, repository: Repository,
                       service_client: ServiceClient) -> TemporaryPasswordResponse:
    user, password = user_service.issue_temporary_password(
        service_client, repository, admin.user_id, admin.profile.email, str(user_id)
    )
    return TemporaryPasswordResponse(user=user, temporary_password=password)


@router.get("/audit-logs", response_model=list[AuditLogEntry], summary="List security audit logs",
            description="Internal Digital Orbit super-admin only.",
            responses=error_responses(HTTPStatus.FORBIDDEN, HTTPStatus.INTERNAL_SERVER_ERROR))
def audit_logs(_super_admin: SuperAdmin, repository: Repository) -> list[AuditLogEntry]:
    return [AuditLogEntry.model_validate(row) for row in repository.list_audit_logs()]
