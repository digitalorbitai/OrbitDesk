"""Authentication endpoints for the staff dashboard."""

from __future__ import annotations

from http import HTTPStatus
from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.api.dependencies import (
    StaffContext,
    UserClientFactory,
    get_staff_context,
    get_user_client_factory,
)
from app.api.openapi import STAFF_ERRORS, error_responses
from app.core.constants import API_V1_PREFIX, AUTH_PATH
from app.domain.enums import ApiTag
from app.schemas.auth import LoginRequest, RefreshRequest, SessionResponse, StaffProfile
from app.services import auth_service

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
def login(body: LoginRequest, client_factory: ClientFactory) -> SessionResponse:
    return auth_service.login(client_factory(None), body.email, body.password)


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
def refresh_session(body: RefreshRequest, client_factory: ClientFactory) -> SessionResponse:
    return auth_service.refresh(client_factory(None), body.refresh_token)


@router.post(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Sign out",
    description="Ends the current session. The client should also discard its stored tokens.",
    responses=STAFF_ERRORS,
)
def logout(staff: Annotated[StaffContext, Depends(get_staff_context)]) -> None:
    auth_service.logout(staff.client)


@router.get(
    "/me",
    response_model=StaffProfile,
    summary="Get the signed-in staff member",
    description="Returns the profile (name and role) of the user identified by the access token.",
    responses=STAFF_ERRORS,
)
def get_me(staff: Annotated[StaffContext, Depends(get_staff_context)]) -> StaffProfile:
    return staff.profile
