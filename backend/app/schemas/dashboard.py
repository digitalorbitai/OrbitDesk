"""Dashboard read/update models. Field names match the database columns."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.domain.enums import TaskStatus


class OfficeSettingsResponse(BaseModel):
    practice_name: str = Field(description="Practice name shown in the dashboard header.")


class CallResponse(BaseModel):
    """A call received by the AI receptionist.

    When AI consent was not granted, only limited fields are populated
    (start time, duration, consent status and, only with separate callback
    consent, the final patient callback number); AI-derived fields are null.
    """

    model_config = ConfigDict(extra="ignore")

    id: int = Field(description="Internal call ID.")
    vapi_call_id: str | None = Field(default=None, description="Vapi's call identifier.")
    created_at: str = Field(description="When the record was created (ISO 8601).")
    call_started_at: str | None = Field(default=None, description="When the call started (ISO 8601).")
    call_duration_seconds: int | None = Field(default=None, description="Call length in seconds.")
    call_status: str | None = Field(default=None, description="Call lifecycle status, e.g. completed.")
    call_type: str | None = Field(default=None, description="Call direction, e.g. inbound.")
    caller_name: str | None = Field(default=None, description="Caller name as stored (in Latin letters).")
    original_name: str | None = Field(
        default=None,
        description=(
            "The caller name exactly as received, kept only when it was converted to Latin "
            "letters (for example from Devanagari). Null when nothing was converted."
        ),
    )
    consent_status: str | None = Field(
        default=None,
        description="AI processing consent: granted, declined, withdrawn, unclear or not_obtained.",
    )
    patient_name: str | None = Field(default=None, description="Name given by the caller.")
    patient_phone: str | None = Field(default=None, description="Final callback number: confirmed calling number or caller-supplied alternate.")
    patient_type: str | None = Field(default=None, description="new_patient, existing_patient or unknown.")
    caller_relationship: str | None = Field(default=None, description="Caller's relationship to the patient.")
    call_purpose: str | None = Field(default=None, description="Main reason for the call.")
    service_requested: str | None = Field(default=None, description="Dental service asked about.")
    reason_for_visit: str | None = Field(default=None, description="Symptoms or reason for the visit, as stated.")
    preferred_appointment_datetime: str | None = Field(default=None, description="Preferred new appointment time, as stated.")
    preferred_callback_time: str | None = Field(default=None, description="Requested callback time, as stated.")
    existing_appointment_datetime: str | None = Field(default=None, description="Existing appointment to change, as stated.")
    appointment_change_type: str | None = Field(default=None, description="cancellation, rescheduling, not_applicable or unknown.")
    summary: str | None = Field(default=None, description="Generated one-line call summary.")
    transcript: str | None = Field(default=None, description="Call transcript (consent granted only).")
    follow_up_status: str = Field(description="Staff follow-up state of the call.")
    requires_follow_up: bool | None = Field(default=None, description="Whether staff must follow up.")
    follow_up_reason: str | None = Field(default=None, description="Why follow-up is required.")
    priority: str | None = Field(default=None, description="Call priority: high, medium or low.")
    suggested_action: str | None = Field(default=None, description="Suggested next step for staff.")
    structured_analysis: dict[str, Any] | None = Field(default=None, description="Raw AI analysis of the call.")


class FollowUpTaskResponse(BaseModel):
    """A staff to-do created from a call that needs follow-up."""

    model_config = ConfigDict(extra="ignore")

    id: int = Field(description="Task ID.")
    call_id: int | None = Field(default=None, description="The call this task belongs to.")
    title: str = Field(description="Short task title.")
    description: str | None = Field(default=None, description="What staff should do.")
    caller_name: str | None = Field(default=None, description="Name to ask for when calling back (in Latin letters).")
    original_name: str | None = Field(
        default=None,
        description=(
            "The name exactly as received, kept only when it was converted to Latin letters "
            "(for example from Devanagari). Null when nothing was converted."
        ),
    )
    patient_phone: str | None = Field(default=None, description="Final callback number from the linked call; not stored on the task.")
    priority: str = Field(description="Task priority: High, Normal or Low.")
    status: str = Field(description="Task status: To-Do, In Progress or Complete.")
    assigned_to: str | None = Field(default=None, description="Staff member the task is assigned to.")
    due_at: str | None = Field(default=None, description="Due date/time (ISO 8601).")
    completed_at: str | None = Field(default=None, description="When the task was completed (ISO 8601).")
    created_at: str = Field(description="When the task was created (ISO 8601).")
    updated_at: str = Field(description="When the task was last changed (ISO 8601).")
    updated_by: str | None = Field(
        default=None,
        description=(
            "ID of the staff member who last changed the task. Null when no staff member "
            "has changed it yet (for example, a task created by the call webhook)."
        ),
    )
    updated_by_name: str | None = Field(
        default=None,
        description="Name of that staff member, as it was when they made the change. Null when updated_by is null.",
    )


class TaskStatusHistoryResponse(BaseModel):
    """One change of a task's status, kept as an audit trail."""

    model_config = ConfigDict(extra="ignore")

    id: int = Field(description="History entry ID.")
    task_id: int = Field(description="The follow-up task that changed.")
    from_status: str | None = Field(default=None, description="Status before the change.")
    to_status: str = Field(description="Status after the change.")
    changed_by: str | None = Field(
        default=None,
        description="ID of the staff member who made the change. Null if it was not made by a signed-in staff member.",
    )
    changed_by_name: str | None = Field(
        default=None,
        description="Name of that staff member, as it was when they made the change.",
    )
    changed_at: str = Field(description="When the status changed (ISO 8601).")


class TaskStatusUpdateRequest(BaseModel):
    status: TaskStatus = Field(
        description="New status. Complete also marks the call's follow-up as Resolved.",
        examples=[TaskStatus.IN_PROGRESS],
    )
