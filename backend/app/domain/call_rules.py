"""Pure business rules for Vapi end-of-call reports (no I/O).

Ported from the original Next.js webhook route. Keep these rules in step with
what the clinic/compliance owners have approved.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone, tzinfo
from typing import Any
from zoneinfo import ZoneInfo

from dateutil import parser as date_parser

from app.core.constants import (
    REPORTING_TIME_ZONE,
    URGENT_APPOINTMENT_WINDOW_HOURS,
    URGENT_APPOINTMENT_WINDOW_SECONDS,
)
from app.domain import messages
from app.domain.enums import (
    CallPriority,
    CallPurpose,
    ConsentStatus,
    TaskPriority,
)


# Purposes that concern an appointment and are prioritised by how soon it is.
APPOINTMENT_PURPOSES = (
    CallPurpose.APPOINTMENT_REQUEST,
    CallPurpose.RESCHEDULING,
    CallPurpose.CANCELLATION,
)


# ---------------------------------------------------------------- helpers --
def as_text(value: Any) -> str | None:
    """Return a trimmed non-empty string, stringify numbers, else None."""
    if isinstance(value, bool):
        return None
    if isinstance(value, str):
        stripped = value.strip()
        return stripped or None
    if isinstance(value, (int, float)):
        if isinstance(value, float) and value.is_integer():
            return str(int(value))
        return str(value)
    return None


def first_not_none(*values: Any) -> Any:
    """Equivalent of chained `??` in the original code."""
    for value in values:
        if value is not None:
            return value
    return None


def normalize_consent(value: Any) -> ConsentStatus:
    """Map free text to a ConsentStatus; anything unrecognised is NOT_OBTAINED."""
    try:
        return ConsentStatus((as_text(value) or "").lower())
    except ValueError:
        return ConsentStatus.NOT_OBTAINED


def parse_datetime(value: str | None, default_tz: tzinfo = timezone.utc) -> datetime | None:
    """Lenient parse. Time ranges keep their first timestamp. Values without
    a timezone are read in `default_tz` (UTC unless stated)."""
    if not value:
        return None
    first = value.split(" to ", 1)[0].strip()
    if not first:
        return None
    try:
        parsed = date_parser.parse(first)
    except (ValueError, OverflowError, TypeError):
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=default_tz)
    return parsed


def parse_clinic_datetime(value: str | None) -> datetime | None:
    """Parse a time the patient gave in clinic-local time, returned in UTC."""
    parsed = parse_datetime(value, default_tz=ZoneInfo(REPORTING_TIME_ZONE))
    if parsed is None:
        return None
    return parsed.astimezone(timezone.utc)


def compute_duration_seconds(started_at: str | None, ended_at: str | None) -> int | None:
    start = parse_datetime(started_at)
    end = parse_datetime(ended_at)
    if start is None or end is None or end < start:
        return None
    return round((end - start).total_seconds())


# ------------------------------------------------------------ text builders --
def build_call_summary(call_purpose: str | None, patient_type: str | None) -> str:
    patient = messages.PATIENT_LABEL.get(patient_type, messages.DEFAULT_PATIENT_LABEL)
    template = messages.SUMMARY_TEMPLATE.get(call_purpose, messages.DEFAULT_SUMMARY)
    return template.format(patient=patient)


def build_follow_up_action(
    call_purpose: str | None,
    service_requested: str | None,
    preferred_appointment: str | None,
    preferred_callback_time: str | None,
    existing_appointment: str | None,
    suggested_action: str,
) -> str:
    service = (service_requested or "").strip()
    appointment = (preferred_appointment or "").strip()
    existing = (existing_appointment or "").strip()
    callback = (preferred_callback_time or "").strip()

    if call_purpose == CallPurpose.APPOINTMENT_REQUEST:
        what = (
            messages.APPOINTMENT_WITH_SERVICE.format(service=service.lower())
            if service
            else messages.APPOINTMENT_GENERIC
        )
        when = messages.FOR_TIME.format(time=appointment) if appointment else ""
        return messages.ARRANGE_APPOINTMENT.format(what=what, when=when)

    if call_purpose == CallPurpose.RESCHEDULING:
        text = messages.RESCHEDULE_BASE
        if existing:
            text += messages.CURRENTLY_SCHEDULED_FOR.format(time=existing)
        if appointment:
            text += messages.RESCHEDULE_TO.format(time=appointment)
        return text + "."

    if call_purpose == CallPurpose.CANCELLATION:
        text = messages.CANCEL_BASE
        if existing:
            text += messages.SCHEDULED_FOR.format(time=existing)
        return text + "."

    if call_purpose == CallPurpose.CALLBACK_REQUEST:
        at = messages.CALLBACK_AT.format(time=callback) if callback else ""
        return messages.CALLBACK.format(at=at)

    if call_purpose == CallPurpose.EMERGENCY:
        return messages.EMERGENCY_ACTION
    if call_purpose == CallPurpose.STAFF_MESSAGE:
        return messages.STAFF_MESSAGE_ACTION
    if call_purpose == CallPurpose.BILLING:
        return messages.BILLING_ACTION

    return suggested_action or messages.DEFAULT_ACTION


# --------------------------------------------------------------- decisions --
@dataclass(frozen=True)
class BusinessDecision:
    requires_follow_up: bool
    priority: CallPriority
    task_priority: TaskPriority
    follow_up_reason: str | None
    suggested_action: str


_EMERGENCY_DECISION = BusinessDecision(
    requires_follow_up=True,
    priority=CallPriority.HIGH,
    task_priority=TaskPriority.HIGH,
    follow_up_reason=messages.EMERGENCY_REASON,
    suggested_action=messages.EMERGENCY_SUGGESTED,
)

_STATIC_DECISIONS: dict[CallPurpose, BusinessDecision] = {
    CallPurpose.CALLBACK_REQUEST: BusinessDecision(
        True, CallPriority.MEDIUM, TaskPriority.NORMAL,
        messages.CALLBACK_REASON, messages.CALLBACK_SUGGESTED,
    ),
    CallPurpose.STAFF_MESSAGE: BusinessDecision(
        True, CallPriority.MEDIUM, TaskPriority.NORMAL,
        messages.STAFF_MESSAGE_REASON, messages.STAFF_MESSAGE_SUGGESTED,
    ),
    CallPurpose.BILLING: BusinessDecision(
        True, CallPriority.LOW, TaskPriority.LOW,
        messages.BILLING_REASON, messages.BILLING_SUGGESTED,
    ),
}

_NO_FOLLOW_UP = BusinessDecision(
    requires_follow_up=False,
    priority=CallPriority.LOW,
    task_priority=TaskPriority.LOW,
    follow_up_reason=None,
    suggested_action=messages.NO_FOLLOW_UP_SUGGESTED,
)


def get_business_decision(
    call_purpose: str | None,
    preferred_appointment: str | None,
    existing_appointment: str | None,
    started_at: str | None,
) -> BusinessDecision:
    call_time = parse_datetime(started_at)

    def within_urgent_window(value: str | None) -> bool:
        appointment_time = parse_datetime(value)
        if appointment_time is None or call_time is None:
            return False
        delta = (appointment_time - call_time).total_seconds()
        return 0 <= delta <= URGENT_APPOINTMENT_WINDOW_SECONDS

    if call_purpose == CallPurpose.EMERGENCY:
        return _EMERGENCY_DECISION

    if call_purpose in APPOINTMENT_PURPOSES:
        preferred_soon = within_urgent_window(preferred_appointment)
        existing_soon = within_urgent_window(existing_appointment)

        if call_purpose == CallPurpose.APPOINTMENT_REQUEST:
            urgent = preferred_soon
        elif call_purpose == CallPurpose.RESCHEDULING:
            urgent = preferred_soon or existing_soon
        else:  # cancellation
            urgent = existing_soon

        if urgent:
            action = messages.URGENT_APPOINTMENT_SUGGESTED.format(
                hours=URGENT_APPOINTMENT_WINDOW_HOURS
            )
        elif call_purpose == CallPurpose.CANCELLATION:
            action = messages.PROCESS_CANCELLATION_SUGGESTED
        else:
            action = messages.COORDINATE_APPOINTMENT_SUGGESTED

        return BusinessDecision(
            requires_follow_up=True,
            priority=CallPriority.HIGH if urgent else CallPriority.MEDIUM,
            task_priority=TaskPriority.HIGH if urgent else TaskPriority.NORMAL,
            follow_up_reason=messages.APPOINTMENT_REASON[CallPurpose(call_purpose)],
            suggested_action=action,
        )

    return _STATIC_DECISIONS.get(call_purpose, _NO_FOLLOW_UP)


def compute_due_at(
    call_purpose: str | None,
    preferred_appointment: str | None,
    existing_appointment: str | None,
    preferred_callback_time: str | None,
    started_at: str | None,
) -> datetime | None:
    """Due date of the follow-up task, in UTC.

    Appointment requests use the first timestamp the patient asked for;
    rescheduling and cancellation use the existing appointment they shared;
    callback requests use the callback time; emergencies are due at the time
    of the call. Anything else has no due date.
    """
    if call_purpose == CallPurpose.APPOINTMENT_REQUEST:
        return parse_clinic_datetime(preferred_appointment)
    if call_purpose in (CallPurpose.RESCHEDULING, CallPurpose.CANCELLATION):
        return parse_clinic_datetime(existing_appointment)
    if call_purpose == CallPurpose.CALLBACK_REQUEST:
        return parse_clinic_datetime(preferred_callback_time)
    if call_purpose == CallPurpose.EMERGENCY:
        return parse_datetime(started_at)
    return None
