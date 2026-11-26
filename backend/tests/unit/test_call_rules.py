from datetime import datetime, timezone

from app.domain.call_rules import (
    as_text, build_call_summary, build_follow_up_action, compute_due_at,
    compute_duration_seconds, get_business_decision, normalize_consent,
    parse_datetime,
)
from app.domain.enums import CallPriority, CallPurpose, ConsentStatus, PatientType, TaskPriority

CALL = "2026-03-01T10:00:00Z"


def test_as_text():
    assert as_text("  hi ") == "hi"
    assert as_text("   ") is None
    assert as_text(5) == "5"
    assert as_text(5.0) == "5"
    assert as_text(True) is None
    assert as_text(None) is None


def test_normalize_consent():
    assert normalize_consent("GRANTED ") == ConsentStatus.GRANTED
    assert normalize_consent("maybe") == ConsentStatus.NOT_OBTAINED
    assert normalize_consent(None) == ConsentStatus.NOT_OBTAINED


def test_duration():
    assert compute_duration_seconds("2026-03-01T10:00:00Z", "2026-03-01T10:01:30Z") == 90
    assert compute_duration_seconds("2026-03-01T10:01:00Z", "2026-03-01T10:00:00Z") is None
    assert compute_duration_seconds(None, "2026-03-01T10:00:00Z") is None


def test_summary():
    assert build_call_summary(CallPurpose.APPOINTMENT_REQUEST, PatientType.NEW_PATIENT) == "New patient looking to book an appointment."
    assert build_call_summary(CallPurpose.EMERGENCY, None) == "Patient reporting a dental emergency."
    assert build_call_summary(CallPurpose.OTHER, None).startswith("Caller contacted")


def test_emergency_is_high():
    d = get_business_decision(CallPurpose.EMERGENCY, None, None, CALL)
    assert (d.requires_follow_up, d.priority, d.task_priority) == (True, CallPriority.HIGH, TaskPriority.HIGH)


def test_appointment_within_48h_is_high():
    d = get_business_decision(CallPurpose.APPOINTMENT_REQUEST, "2026-03-02T09:00:00Z", None, CALL)
    assert d.priority == CallPriority.HIGH and d.task_priority == TaskPriority.HIGH


def test_appointment_later_is_medium():
    d = get_business_decision(CallPurpose.APPOINTMENT_REQUEST, "2026-03-20T09:00:00Z", None, CALL)
    assert d.priority == CallPriority.MEDIUM and d.task_priority == TaskPriority.NORMAL


def test_cancellation_uses_existing_appointment():
    soon = get_business_decision(CallPurpose.CANCELLATION, None, "2026-03-02T09:00:00Z", CALL)
    later = get_business_decision(CallPurpose.CANCELLATION, None, "2026-04-02T09:00:00Z", CALL)
    assert soon.priority == CallPriority.HIGH
    assert later.priority == CallPriority.MEDIUM
    assert later.suggested_action == "Review and process the cancellation request"


def test_rescheduling_either_date():
    d = get_business_decision(CallPurpose.RESCHEDULING, "2026-05-01T09:00:00Z", "2026-03-02T09:00:00Z", CALL)
    assert d.priority == CallPriority.HIGH


def test_past_or_unparseable_not_high():
    assert get_business_decision(CallPurpose.APPOINTMENT_REQUEST, "2026-02-01T09:00:00Z", None, CALL).priority == CallPriority.MEDIUM
    assert get_business_decision(CallPurpose.APPOINTMENT_REQUEST, "sometime soon", None, CALL).priority == CallPriority.MEDIUM


def test_static_and_default():
    assert get_business_decision(CallPurpose.BILLING, None, None, CALL).priority == CallPriority.LOW
    assert get_business_decision(CallPurpose.CALLBACK_REQUEST, None, None, CALL).task_priority == TaskPriority.NORMAL
    assert get_business_decision(CallPurpose.SPAM, None, None, CALL).requires_follow_up is False
    assert get_business_decision(None, None, None, CALL).requires_follow_up is False


def test_follow_up_action_text():
    assert build_follow_up_action(CallPurpose.APPOINTMENT_REQUEST, "Cleaning", "Friday", None, None, "x") == \
        "Contact the patient to arrange a cleaning appointment for Friday."
    assert build_follow_up_action(CallPurpose.RESCHEDULING, None, "Mon", None, "Fri", "x") == \
        "Contact the patient to reschedule their existing appointment currently scheduled for Fri to Mon."
    assert build_follow_up_action(CallPurpose.CALLBACK_REQUEST, None, None, "5pm", None, "x") == \
        "Return the patient's call at 5pm and address their request."
    assert build_follow_up_action(CallPurpose.OTHER, None, None, None, None, "Do X") == "Do X"


def test_urgent_suggestion_mentions_window():
    d = get_business_decision(CallPurpose.APPOINTMENT_REQUEST, "2026-03-02T09:00:00Z", None, CALL)
    assert d.suggested_action.endswith("within 48 hours")


def test_parse_datetime_keeps_first_timestamp_of_range():
    assert parse_datetime("Saturday, November 28, 2026, 1:00 PM to 4:00 PM") == datetime(2026, 11, 28, 13, 0, tzinfo=timezone.utc)
    assert parse_datetime("sometime soon") is None
    assert parse_datetime("") is None
    assert parse_datetime(None) is None


def test_appointment_range_within_48h_is_high():
    d = get_business_decision(
        CallPurpose.APPOINTMENT_REQUEST,
        "Monday, March 2, 2026, 9:00 AM to 11:00 AM",
        None,
        CALL,
    )
    assert d.priority == CallPriority.HIGH


def test_due_at_appointment_request():
    # 1:00 PM clinic time (America/Toronto, EST) is 18:00 UTC.
    assert compute_due_at(
        CallPurpose.APPOINTMENT_REQUEST,
        "Saturday, November 28, 2026, 1:00 PM to 4:00 PM",
        None, None, CALL,
    ) == datetime(2026, 11, 28, 18, 0, tzinfo=timezone.utc)


def test_due_at_reschedule_and_cancellation_use_existing():
    existing = "Friday, March 6, 2026, 10:00 AM to 11:00 AM"
    expected = datetime(2026, 3, 6, 15, 0, tzinfo=timezone.utc)
    assert compute_due_at(CallPurpose.RESCHEDULING, "Monday, March 9, 2026, 9:00 AM", existing, None, CALL) == expected
    assert compute_due_at(CallPurpose.CANCELLATION, None, existing, None, CALL) == expected


def test_due_at_callback_and_emergency():
    assert compute_due_at(
        CallPurpose.CALLBACK_REQUEST, None, None,
        "Sunday, November 29, 2026, 10:00 AM", CALL,
    ) == datetime(2026, 11, 29, 15, 0, tzinfo=timezone.utc)
    assert compute_due_at(CallPurpose.EMERGENCY, None, None, None, CALL) == datetime(2026, 3, 1, 10, 0, tzinfo=timezone.utc)


def test_due_at_none_when_no_time_given():
    assert compute_due_at(CallPurpose.APPOINTMENT_REQUEST, None, None, None, CALL) is None
    assert compute_due_at(CallPurpose.APPOINTMENT_REQUEST, "", None, None, CALL) is None
    assert compute_due_at(CallPurpose.BILLING, None, None, None, CALL) is None
    assert compute_due_at(None, None, None, None, CALL) is None
