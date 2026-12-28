"""Authentication endpoints for the staff dashboard."""

from __future__ import annotations

from http import HTTPStatus
from typing import Annotated

from fastapi import APIRouter, Depends, Request, status

from app.api.dependencies import (
    StaffContext,
    UserClientFactory,
    get_authenticated_context,
    get_staff_context,
    get_user_client_factory,
)
from app.api.openapi import STAFF_ERRORS, error_responses
from app.core.constants import API_V1_PREFIX, AUTH_PATH
from app.domain.enums import ApiTag
from app.schemas.auth import LoginRequest, RefreshRequest, SessionResponse, StaffProfile
from app.schemas.users import ChangePasswordRequest
from app.services import auth_service
from app.services.login_geo import request_context

router = APIRouter(prefix=f"{API_V1_PREFIX}{AUTH_PATH}", tags=[ApiTag.AUTH])

ClientFactory = Annotated[UserClientFactory, Depends(get_user_client_factory)]


@router.post(
    "/login",
    response_model=SessionResponse,
    summary="Sign in a staff member",
    description=(
        "Checks the email and password with Supabase Auth and confirms the account has "
        "a staff profile. Returns an access token (send it as `Authorization: Bearer ...` "
        "on all other dashboard endpoints), a refresh token and the staff profile."
    ),
    responses=error_responses(
        HTTPStatus.UNAUTHORIZED, HTTPStatus.FORBIDDEN, HTTPStatus.INTERNAL_SERVER_ERROR
    ),
)
def login(
    body: LoginRequest, request: Request, client_factory: ClientFactory
) -> SessionResponse:
    context = request_context(
        request.client.host if request.client else None, request.headers
    )
    return auth_service.login(client_factory(None), body.email, body.password, context)


@router.post(
    "/refresh",
    response_model=SessionResponse,
    summary="Refresh an expired session",
    description=(
        "Exchanges a refresh token for a new access token. Call this when another "
        "endpoint returns 401 because the access token has expired."
    ),
    responses=error_responses(
        HTTPStatus.UNAUTHORIZED, HTTPStatus.FORBIDDEN, HTTPStatus.INTERNAL_SERVER_ERROR
    ),
)
def refresh_session(
    body: RefreshRequest, request: Request, client_factory: ClientFactory
) -> SessionResponse:
    context = request_context(
        request.client.host if request.client else None, request.headers
    )
    return auth_service.refresh(client_factory(None), body.refresh_token, context)


@router.post(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Sign out",
    description="Ends the current session. The client should also discard its stored tokens.",
    responses=STAFF_ERRORS,
)
def logout(staff: Annotated[StaffContext, Depends(get_authenticated_context)]) -> None:
    auth_service.logout(staff.client, staff.user_id, staff.profile.email)


@router.get(
    "/me",
    response_model=StaffProfile,
    summary="Get the signed-in staff member",
    description="Returns the profile (name and role) of the user identified by the access token.",
    responses=STAFF_ERRORS,
)
def get_me(staff: Annotated[StaffContext, Depends(get_authenticated_context)]) -> StaffProfile:
    return staff.profile


@router.post(
    "/change-password",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Change the signed-in user's password",
    description="Requires the current/temporary password and enforces the minimum password strength. Clears the forced-change flag.",
    responses=error_responses(HTTPStatus.UNAUTHORIZED, HTTPStatus.FORBIDDEN, HTTPStatus.UNPROCESSABLE_ENTITY, HTTPStatus.INTERNAL_SERVER_ERROR),
)
def change_password(
    body: ChangePasswordRequest,
    staff: Annotated[StaffContext, Depends(get_authenticated_context)],
    client_factory: ClientFactory,
) -> None:
    auth_service.change_password(
        staff.client, client_factory(None), staff.user_id, staff.profile.email,
        body.current_password, body.new_password,
    )
