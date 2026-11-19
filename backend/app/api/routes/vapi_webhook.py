"""HTTP route: POST /api/vapi/webhook (Vapi end-of-call reports)."""

from __future__ import annotations

import hmac
import logging
from collections.abc import Callable
from http import HTTPStatus
from typing import Any

from fastapi import APIRouter, Depends, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse
from pydantic import ValidationError

from app.api.openapi import error_responses
from app.core.config import get_settings
from app.core.constants import (
    AUTHORIZATION_HEADER,
    BEARER_SCHEME,
    PAYLOAD_MESSAGE_KEY,
    PAYLOAD_TYPE_KEY,
    VAPI_WEBHOOK_PATH,
)
from app.core.database import ConfigurationError, get_service_client
from app.core.error_messages import ErrorMessage
from app.domain.enums import ApiTag, VapiMessageType
from app.repositories.call_repository import CallRepository
from app.schemas.responses import ErrorResponse, IgnoredResponse, ResponseModel
from app.schemas.vapi import VapiEndOfCallMessage
from app.services.call_report_service import process_end_of_call_report

logger = logging.getLogger(__name__)
router = APIRouter(tags=[ApiTag.VAPI])

ClientFactory = Callable[[], Any]


def get_client_factory() -> ClientFactory:
    """Dependency returning the DB client factory. Tests override it with a
    fake; the client is only built after the request is authenticated."""
    return get_service_client


def _respond(status: HTTPStatus, body: ResponseModel) -> JSONResponse:
    return JSONResponse(body.to_body(), status_code=status.value)


def _is_authorized(authorization: str, secret: str | None) -> bool:
    if not secret:
        return False
    return hmac.compare_digest(authorization, f"{BEARER_SCHEME} {secret}")


@router.post(
    VAPI_WEBHOOK_PATH,
    summary="Receive a Vapi end-of-call report",
    description=(
        "Called by Vapi when a call ends. Authenticated with `Authorization: Bearer "
        "<VAPI_WEBHOOK_SECRET>`. Other message types are acknowledged and ignored. "
        "If AI consent was granted the call is stored in full and a follow-up task is "
        "created or refreshed when the call needs one; otherwise only the caller's phone "
        "number, start time and anything they volunteered are stored and any existing "
        "task is deleted. Re-delivery is safe and keeps staff-managed status."
    ),
    responses=error_responses(
        HTTPStatus.BAD_REQUEST, HTTPStatus.UNAUTHORIZED, HTTPStatus.INTERNAL_SERVER_ERROR
    ),
)
async def receive_vapi_webhook(
    request: Request, client_factory: ClientFactory = Depends(get_client_factory)
) -> JSONResponse:
    try:
        if not _is_authorized(
            request.headers.get(AUTHORIZATION_HEADER) or "", get_settings().vapi_webhook_secret
        ):
            return _respond(HTTPStatus.UNAUTHORIZED, ErrorResponse(error=ErrorMessage.UNAUTHORIZED))

        try:
            body = await request.json()
        except ValueError:
            return _respond(HTTPStatus.BAD_REQUEST, ErrorResponse(error=ErrorMessage.INVALID_JSON))

        message = body.get(PAYLOAD_MESSAGE_KEY) if isinstance(body, dict) else None
        if not isinstance(message, dict) or message.get(PAYLOAD_TYPE_KEY) != VapiMessageType.END_OF_CALL_REPORT:
            return _respond(HTTPStatus.OK, IgnoredResponse())

        try:
            report = VapiEndOfCallMessage.model_validate(message)
        except ValidationError:
            return _respond(HTTPStatus.BAD_REQUEST, ErrorResponse(error=ErrorMessage.INVALID_REPORT))

        try:
            repository = CallRepository(client_factory())
        except ConfigurationError as exc:
            return _respond(HTTPStatus.INTERNAL_SERVER_ERROR, ErrorResponse(error=str(exc)))

        # supabase-py is synchronous; keep it off the event loop.
        result = await run_in_threadpool(process_end_of_call_report, report, repository)
        return _respond(result.status, result.body)
    except Exception:  # noqa: BLE001
        logger.exception("Vapi webhook error")
        return _respond(
            HTTPStatus.INTERNAL_SERVER_ERROR, ErrorResponse(error=ErrorMessage.WEBHOOK_FAILED)
        )
