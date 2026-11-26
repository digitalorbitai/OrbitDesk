"""Database row shapes written by the backend (`calls`, `follow_up_tasks`)."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel

from app.domain.enums import (
    CallPriority,
    ConsentStatus,
    FollowUpStatus,
    TaskPriority,
    TaskStatus,
)


class CallRecord(BaseModel):
    """Row of `calls`. Fields left as None are deliberately not stored
    (minimal storage when AI consent was not granted)."""

    vapi_call_id: str
    consent_status: ConsentStatus
    follow_up_status: FollowUpStatus
    updated_at: datetime

    caller_name: str | None = None
    original_name: str | None = None  # caller_name as received, when it was converted to Latin
    caller_phone: str | None = None
    patient_name: str | None = None
    patient_phone: str | None = None
    patient_type: str | None = None
    caller_relationship: str | None = None

    call_started_at: str | None = None
    call_duration_seconds: int | None = None
    call_status: str | None = None
    call_type: str | None = None

    summary: str | None = None
    transcript: str | None = None

    call_purpose: str | None = None
    service_requested: str | None = None
    reason_for_visit: str | None = None
    preferred_appointment_datetime: str | None = None
    preferred_callback_time: str | None = None
    existing_appointment_datetime: str | None = None
    appointment_change_type: str | None = None
    appointment_outcome: str | None = None

    requires_follow_up: bool | None = None
    follow_up_reason: str | None = None
    priority: CallPriority | None = None
    suggested_action: str | None = None
    structured_analysis: dict[str, Any] | None = None


class FollowUpTaskRecord(BaseModel):
    """Row of `follow_up_tasks` (new task)."""

    call_id: int
    title: str
    description: str
    caller_name: str
    original_name: str | None = None
    caller_phone: str | None
    priority: TaskPriority
    status: TaskStatus = TaskStatus.TO_DO
    due_at: datetime | None = None


class FollowUpTaskDetails(BaseModel):
    """Fields refreshed on an existing task. Status, assignee and completion
    date are staff-managed and intentionally absent."""

    title: str
    description: str
    caller_name: str
    original_name: str | None = None
    caller_phone: str | None
    priority: TaskPriority
    due_at: datetime | None = None
    updated_at: datetime


class TaskStatusUpdate(BaseModel):
    """Staff-driven status change on a follow-up task."""

    status: TaskStatus
    completed_at: datetime | None
    updated_at: datetime


class CallFollowUpStatusUpdate(BaseModel):
    """Mirror of the task status on the parent call."""

    follow_up_status: FollowUpStatus
    updated_at: datetime
