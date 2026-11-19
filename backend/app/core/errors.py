"""Framework-agnostic application errors."""

from __future__ import annotations

from http import HTTPStatus

from app.core.error_messages import ErrorMessage


class ApiError(Exception):
    """An error that maps directly to an HTTP response."""

    def __init__(self, status: HTTPStatus, message: ErrorMessage) -> None:
        super().__init__(message.value)
        self.status = status
        self.message = message
