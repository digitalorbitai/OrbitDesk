"""Exception handlers: every error is returned as `{"error": "<message>"}`."""

from __future__ import annotations

import logging
from http import HTTPStatus

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.core.database import ConfigurationError
from app.core.error_messages import ErrorMessage
from app.core.errors import ApiError
from app.repositories.common import PersistenceError
from app.schemas.responses import ErrorResponse

logger = logging.getLogger(__name__)


def _json(status: HTTPStatus, message: str, call_id: int | None = None) -> JSONResponse:
    return JSONResponse(
        ErrorResponse(error=message, call_id=call_id).to_body(), status_code=status.value
    )


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(ApiError)
    async def _api_error(_: Request, exc: ApiError) -> JSONResponse:
        return _json(exc.status, exc.message.value)

    @app.exception_handler(PersistenceError)
    async def _persistence_error(_: Request, exc: PersistenceError) -> JSONResponse:
        logger.error("Persistence failure (%s)", exc.operation)
        return _json(HTTPStatus.INTERNAL_SERVER_ERROR, exc.client_message.value, exc.call_id)

    @app.exception_handler(ConfigurationError)
    async def _configuration_error(_: Request, exc: ConfigurationError) -> JSONResponse:
        return _json(HTTPStatus.INTERNAL_SERVER_ERROR, ErrorMessage.CONFIGURATION_MISSING.value)
