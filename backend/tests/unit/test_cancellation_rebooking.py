from datetime import timezone

from app.domain.call_rules import (
    build_call_summary,
    build_follow_up_action,
    compute_due_at,
    get_business_decision,
)
from scripts.manage_vapi_structured_output import SCHEMA_PROPERTIES
from scripts.update_sharma_cancellation_rebooking_prompts import (
    MARKER,
    transform_prompt,
)

EXISTING = "2027-01-08T11:30:00-05:00"
PREFERRED = "2027-01-06T10:00:00-05:00"
SECONDARY = "2027-01-07T14:00:00-05:00"
STARTED = "2026-12-28T15:00:00Z"


def test_cancellation_only_unchanged():
    assert build_call_summary("cancellation", "existing_patient", existing_appointment=EXISTING) == (
        "Existing patient looking to cancel an appointment."
    )
    action = build_follow_up_action(
        "cancellation", None, None, None, EXISTING, "fallback"
    )
    assert "process cancellation" in action
    assert "rebook" not in action.lower()
    due = compute_due_at("cancellation", None, EXISTING, None, STARTED)
    assert due.astimezone(timezone.utc).isoformat() == "2027-01-08T16:30:00+00:00"


def test_cancellation_with_rebooking_preferred_and_secondary():
    summary = build_call_summary(
        "cancellation",
        "existing_patient",
        preferred_appointment=PREFERRED,
        secondary_preferred_appointment=SECONDARY,
        existing_appointment=EXISTING,
    )
    assert "looking to cancel" in summary
    assert "Rebooking preferred:" in summary
    assert "Alternative preference:" in summary

    action = build_follow_up_action(
        "cancellation",
        None,
        PREFERRED,
        None,
        EXISTING,
        "fallback",
        secondary_preferred_appointment=SECONDARY,
    )
    assert "process cancellation" in action
    assert "Help the patient rebook" in action
    assert "Alternative preference:" in action

    decision = get_business_decision("cancellation", PREFERRED, EXISTING, STARTED)
    assert "help the patient rebook" in decision.suggested_action


def test_cancellation_due_uses_earlier_existing_or_rebooking_primary():
    due = compute_due_at("cancellation", PREFERRED, EXISTING, None, STARTED)
    assert due.astimezone(timezone.utc).isoformat() == "2027-01-06T15:00:00+00:00"

    later_preferred = "2027-01-12T10:00:00-05:00"
    due = compute_due_at("cancellation", later_preferred, EXISTING, None, STARTED)
    assert due.astimezone(timezone.utc).isoformat() == "2027-01-08T16:30:00+00:00"


def test_structured_output_descriptions_cover_cancellation_rebooking():
    assert "cancellation (not rescheduling)" in SCHEMA_PROPERTIES["callPurpose"]["description"]
    assert "rebooking after a cancellation" in SCHEMA_PROPERTIES["preferredAppointmentDateTime"]["description"]
    assert "rebooking after a cancellation" in SCHEMA_PROPERTIES["secondaryPreferredAppointmentDateTime"]["description"]
    assert "use cancellation" in SCHEMA_PROPERTIES["appointmentChangeType"]["description"]


def test_prompt_transformation_is_idempotent_and_before_closing():
    prompt = (
        "Do not ask for a secondary preference if the caller does not offer one.\n\n"
        "## Mandatory closing and consent-decline override — December 22, 2026\n"
        "Is there anything else I can help you with?"
    )
    transformed = transform_prompt(prompt)
    assert MARKER in transformed
    assert transformed.index(MARKER) < transformed.index("Mandatory closing")
    assert "cancel only" in transformed
    assert "mandatory cancellation rebooking section" in transformed
    assert transform_prompt(transformed) == transformed
