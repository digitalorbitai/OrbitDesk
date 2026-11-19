"""Webhook response bodies (camelCase on the wire, as the original API)."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel


class ResponseModel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    def to_body(self) -> dict:
        return self.model_dump(by_alias=True, exclude_none=True, mode="json")


class IgnoredResponse(ResponseModel):
    received: bool = True
    ignored: bool = True


class ErrorResponse(ResponseModel):
    error: str
    call_id: int | None = None


class MinimalStorageResponse(ResponseModel):
    success: bool = True
    call_id: int
    consent_status: str
    minimal_storage: bool = True
    stored_fields: list[str]
    requires_follow_up: bool = False
    task_created: bool = False


class FullStorageResponse(ResponseModel):
    success: bool = True
    call_id: int
    vapi_call_id: str
    consent_status: str
    minimal_storage: bool = False
    requires_follow_up: bool
    task_created_or_updated: bool
    structured_output_received: bool
