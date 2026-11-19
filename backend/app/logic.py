"""Pure business logic for Vapi end-of-call reports (no I/O).

Ported from the original Next.js webhook route. Keep these rules in step with
what the clinic/compliance owners have approved.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from dateutil import parser as date_parser

VALID_CONSENT_STATUSES = ("granted", "declined", "withdrawn", "unclear", "not_obtained")
HOURS_48_SECONDS = 48 * 60 * 60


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


def normalize_consent(value: Any) -> str:
    consent = (as_text(value) or "").lower()
    return consent if consent in VALID_CONSENT_STATUSES else "not_obtained"


def parse_datetime(value: str | None) -> datetime | None:
    """Lenient parse. Values without a timezone are treated as UTC."""
    if not value:
        return None
    try:
        parsed = date_parser.parse(value)
    except (ValueError, OverflowError, TypeError):
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


def compute_duration_seconds(started_at: str | None, ended_at: str | None) -> int | None:
    start = parse_datetime(started_at)
    end = parse_datetime(ended_at)
    if start is None or end is None or end < start:
        return None
    return round((end - start).total_seconds())


def build_call_summary(call_purpose: str | None, patient_type: str | None) -> str:
    if patient_type == "new_patient":
        patient = "New patient"
    elif patient_type == "existing_patient":
        patient = "Existing patient"
    else:
        patient = "Patient"

    summaries = {
        "appointment_request": f"{patient} looking to book an appointment.",
        "rescheduling": f"{patient} looking to reschedule an appointment.",
        "cancellation": f"{patient} looking to cancel an appointment.",
        "callback_request": "Caller requesting a callback.",
        "emergency": "Patient reporting a dental emergency.",
        "billing": "Caller enquiring about billing.",
        "staff_message": "Caller leaving a message for clinic staff.",
    }
    return summaries.get(
        call_purpose or "", "Caller contacted the clinic with a general inquiry."
    )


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

    if call_purpose == "appointment_request":
        what = f"a {service.lower()} appointment" if service else "an appointment"
        return f"Contact the patient to arrange {what}" + (
            f" for {appointment}." if appointment else "."
        )

    if call_purpose == "rescheduling":
        text = "Contact the patient to reschedule their existing appointment"
        if existing:
            text += f" currently scheduled for {existing}"
        if appointment:
            text += f" to {appointment}"
        return text + "."

    if call_purpose == "cancellation":
        text = "Contact the patient to process cancellation of their existing appointment"
        if existing:
            text += f" scheduled for {existing}"
        return text + "."

    if call_purpose == "callback_request":
        at = f" at {callback}" if callback else ""
        return f"Return the patient's call{at} and address their request."

    if call_purpose == "emergency":
        return "Contact the patient promptly regarding their reported dental emergency."

    if call_purpose == "staff_message":
        return (
            "Review the patient's message and forward it to the appropriate "
            "clinic staff member."
        )

    if call_purpose == "billing":
        return "Contact the patient to address their billing inquiry."

    return suggested_action or "Review the call and determine the appropriate follow-up action."


@dataclass(frozen=True)
class BusinessDecision:
    requires_follow_up: bool
    priority: str
    task_priority: str
    follow_up_reason: str | None
    suggested_action: str


_STATIC_DECISIONS: dict[str, BusinessDecision] = {
    "callback_request": BusinessDecision(
        True, "medium", "Normal", "Caller requested a callback", "Return the caller's phone call"
    ),
    "staff_message": BusinessDecision(
        True,
        "medium",
        "Normal",
        "Caller left a message for clinic staff",
        "Review the call details and respond to the caller",
    ),
    "billing": BusinessDecision(
        True,
        "low",
        "Low",
        "Billing inquiry requires staff review",
        "Review the billing inquiry and respond if necessary",
    ),
}

_NO_FOLLOW_UP = BusinessDecision(
    False, "low", "Low", None, "No staff follow-up indicated by the call purpose"
)


def get_business_decision(
    call_purpose: str | None,
    preferred_appointment: str | None,
    existing_appointment: str | None,
    started_at: str | None,
) -> BusinessDecision:
    call_time = parse_datetime(started_at)

    def within_48_hours(value: str | None) -> bool:
        appointment_time = parse_datetime(value)
        if appointment_time is None or call_time is None:
            return False
        delta = (appointment_time - call_time).total_seconds()
        return 0 <= delta <= HOURS_48_SECONDS

    if call_purpose == "emergency":
        return BusinessDecision(
            True,
            "high",
            "High",
            "Dental emergency requiring clinic attention",
            "Review the emergency request and contact the caller promptly",
        )

    if call_purpose in ("appointment_request", "rescheduling", "cancellation"):
        preferred_soon = within_48_hours(preferred_appointment)
        existing_soon = within_48_hours(existing_appointment)

        if call_purpose == "appointment_request":
            high = preferred_soon
        elif call_purpose == "rescheduling":
            high = preferred_soon or existing_soon
        else:
            high = existing_soon

        reasons = {
            "appointment_request": "Patient requested an appointment",
            "rescheduling": "Patient requested appointment rescheduling",
            "cancellation": "Patient requested appointment cancellation",
        }
        if high:
            action = "Contact the patient promptly regarding the appointment within 48 hours"
        elif call_purpose == "cancellation":
            action = "Review and process the cancellation request"
        else:
            action = "Contact the patient to coordinate an appointment"

        return BusinessDecision(
            True,
            "high" if high else "medium",
            "High" if high else "Normal",
            reasons[call_purpose],
            action,
        )

    return _STATIC_DECISIONS.get(call_purpose or "", _NO_FOLLOW_UP)
