"""Shared OpenAPI documentation fragments."""

from __future__ import annotations

from http import HTTPStatus
from typing import Any

from app.domain.enums import ApiTag
from app.schemas.responses import ErrorResponse

TAGS_METADATA = [
    {"name": ApiTag.AUTH.value, "description": "Staff sign-in, session refresh and identity."},
    {"name": ApiTag.OFFICE.value, "description": "Practice-level settings shown in the dashboard."},
    {"name": ApiTag.CALLS.value, "description": "Calls handled by the AI receptionist."},
    {"name": ApiTag.FOLLOW_UP_TASKS.value, "description": "Staff to-dos created from calls that need follow-up."},
    {"name": ApiTag.VAPI.value, "description": "Inbound webhook called by Vapi (not used by the dashboard)."},
    {"name": ApiTag.USERS.value, "description": "Clinic user administration and internal audit logs."},
    {"name": ApiTag.SYSTEM.value, "description": "Operational endpoints."},
]

_DESCRIPTIONS = {
    HTTPStatus.BAD_REQUEST: "The request is invalid (for example, a bad reporting period).",
    HTTPStatus.UNAUTHORIZED: "Missing, invalid or expired credentials.",
    HTTPStatus.FORBIDDEN: "Signed in, but this account has no staff profile.",
    HTTPStatus.NOT_FOUND: "The requested item does not exist or is not visible to this user.",
    HTTPStatus.CONFLICT: "The request conflicts with an existing record.",
    HTTPStatus.UNPROCESSABLE_ENTITY: "The request is valid JSON but fails a business rule.",
    HTTPStatus.INTERNAL_SERVER_ERROR: "A database or configuration problem on the server.",
}


def error_responses(*statuses: HTTPStatus) -> dict[int | str, dict[str, Any]]:
    """OpenAPI `responses` entries for the given error statuses."""
    return {
        status.value: {"model": ErrorResponse, "description": _DESCRIPTIONS[status]}
        for status in statuses
    }


STAFF_ERRORS = error_responses(
    HTTPStatus.UNAUTHORIZED, HTTPStatus.FORBIDDEN, HTTPStatus.INTERNAL_SERVER_ERROR
)
