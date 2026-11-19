from app.logic import (
    as_text, build_call_summary, build_follow_up_action, compute_duration_seconds,
    get_business_decision, normalize_consent,
)

CALL = "2026-03-01T10:00:00Z"


def test_as_text():
    assert as_text("  hi ") == "hi"
    assert as_text("   ") is None
    assert as_text(5) == "5"
    assert as_text(5.0) == "5"
    assert as_text(True) is None
    assert as_text(None) is None


def test_normalize_consent():
    assert normalize_consent("GRANTED ") == "granted"
    assert normalize_consent("maybe") == "not_obtained"
    assert normalize_consent(None) == "not_obtained"


def test_duration():
    assert compute_duration_seconds("2026-03-01T10:00:00Z", "2026-03-01T10:01:30Z") == 90
    assert compute_duration_seconds("2026-03-01T10:01:00Z", "2026-03-01T10:00:00Z") is None
    assert compute_duration_seconds(None, "2026-03-01T10:00:00Z") is None


def test_summary():
    assert build_call_summary("appointment_request", "new_patient") == "New patient looking to book an appointment."
    assert build_call_summary("emergency", None) == "Patient reporting a dental emergency."
    assert build_call_summary("other", None).startswith("Caller contacted")


def test_emergency_is_high():
    d = get_business_decision("emergency", None, None, CALL)
    assert (d.requires_follow_up, d.priority, d.task_priority) == (True, "high", "High")


def test_appointment_within_48h_is_high():
    d = get_business_decision("appointment_request", "2026-03-02T09:00:00Z", None, CALL)
    assert d.priority == "high" and d.task_priority == "High"


def test_appointment_later_is_medium():
    d = get_business_decision("appointment_request", "2026-03-20T09:00:00Z", None, CALL)
    assert d.priority == "medium" and d.task_priority == "Normal"


def test_cancellation_uses_existing_appointment():
    soon = get_business_decision("cancellation", None, "2026-03-02T09:00:00Z", CALL)
    later = get_business_decision("cancellation", None, "2026-04-02T09:00:00Z", CALL)
    assert soon.priority == "high"
    assert later.priority == "medium"
    assert later.suggested_action == "Review and process the cancellation request"


def test_rescheduling_either_date():
    d = get_business_decision("rescheduling", "2026-05-01T09:00:00Z", "2026-03-02T09:00:00Z", CALL)
    assert d.priority == "high"


def test_past_or_unparseable_not_high():
    assert get_business_decision("appointment_request", "2026-02-01T09:00:00Z", None, CALL).priority == "medium"
    assert get_business_decision("appointment_request", "sometime soon", None, CALL).priority == "medium"


def test_static_and_default():
    assert get_business_decision("billing", None, None, CALL).priority == "low"
    assert get_business_decision("callback_request", None, None, CALL).task_priority == "Normal"
    assert get_business_decision("spam", None, None, CALL).requires_follow_up is False
    assert get_business_decision(None, None, None, CALL).requires_follow_up is False


def test_follow_up_action_text():
    assert build_follow_up_action("appointment_request", "Cleaning", "Friday", None, None, "x") == \
        "Contact the patient to arrange a cleaning appointment for Friday."
    assert build_follow_up_action("rescheduling", None, "Mon", None, "Fri", "x") == \
        "Contact the patient to reschedule their existing appointment currently scheduled for Fri to Mon."
    assert build_follow_up_action("callback_request", None, None, "5pm", None, "x") == \
        "Return the patient's call at 5pm and address their request."
    assert build_follow_up_action("other", None, None, None, None, "Do X") == "Do X"
