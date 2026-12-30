from datetime import datetime, timezone

from app.domain import messages
from app.domain.call_rules import (
    as_text, build_call_summary, build_follow_up_action, compute_due_at,
    compute_duration_seconds, compute_task_priority, format_time_for_display,
    get_business_decision, is_urgent_procedure, normalize_consent,
    parse_clinic_datetime, parse_datetime,
)
from app.domain.enums import CallPurpose, ConsentStatus, PatientType, TaskPriority

CALL = "2026-03-01T10:00:00Z"
# A Thursday call: 2026-11-26 18:00 UTC is 13:00 in Toronto.
THU_CALL = "2026-11-26T18:00:00Z"
THU_NOW = datetime(2026, 11, 26, 18, 0, tzinfo=timezone.utc)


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


def test_emergency_needs_follow_up():
    d = get_business_decision(CallPurpose.EMERGENCY, None, None, CALL)
    assert d.requires_follow_up is True
    assert d.follow_up_reason == messages.EMERGENCY_REASON
    assert d.suggested_action == messages.EMERGENCY_SUGGESTED


def test_appointment_within_48h_is_urgent():
    d = get_business_decision(CallPurpose.APPOINTMENT_REQUEST, "2026-03-02T09:00:00Z", None, CALL)
    assert d.requires_follow_up is True
    assert d.suggested_action.endswith("within 48 hours")


def test_appointment_later_is_not_urgent():
    d = get_business_decision(CallPurpose.APPOINTMENT_REQUEST, "2026-03-20T09:00:00Z", None, CALL)
    assert d.suggested_action == messages.COORDINATE_APPOINTMENT_SUGGESTED


def test_cancellation_uses_existing_appointment():
    soon = get_business_decision(CallPurpose.CANCELLATION, None, "2026-03-02T09:00:00Z", CALL)
    later = get_business_decision(CallPurpose.CANCELLATION, None, "2026-04-02T09:00:00Z", CALL)
    assert soon.suggested_action.endswith("within 48 hours")
    assert later.suggested_action == "Review and process the cancellation request"


def test_rescheduling_either_date():
    d = get_business_decision(CallPurpose.RESCHEDULING, "2026-05-01T09:00:00Z", "2026-03-02T09:00:00Z", CALL)
    assert d.suggested_action.endswith("within 48 hours")


def test_past_or_unparseable_not_urgent():
    assert get_business_decision(CallPurpose.APPOINTMENT_REQUEST, "2026-02-01T09:00:00Z", None, CALL).suggested_action == messages.COORDINATE_APPOINTMENT_SUGGESTED
    assert get_business_decision(CallPurpose.APPOINTMENT_REQUEST, "sometime soon", None, CALL).suggested_action == messages.COORDINATE_APPOINTMENT_SUGGESTED


def test_static_and_default():
    assert get_business_decision(CallPurpose.BILLING, None, None, CALL).follow_up_reason == messages.BILLING_REASON
    assert get_business_decision(CallPurpose.CALLBACK_REQUEST, None, None, CALL).follow_up_reason == messages.CALLBACK_REASON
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


def test_appointment_range_within_48h_is_urgent():
    d = get_business_decision(
        CallPurpose.APPOINTMENT_REQUEST,
        "Monday, March 2, 2026, 9:00 AM to 11:00 AM",
        None,
        CALL,
    )
    assert d.suggested_action.endswith("within 48 hours")


def test_parse_part_of_day_with_explicit_date():
    # Morning/afternoon/evening resolve to the start of that window, Toronto time.
    assert parse_clinic_datetime("Friday, November 27, 2026, morning") == datetime(2026, 11, 27, 14, 0, tzinfo=timezone.utc)
    assert parse_clinic_datetime("Saturday, November 28, 2026, afternoon") == datetime(2026, 11, 28, 18, 0, tzinfo=timezone.utc)
    assert parse_clinic_datetime("Saturday, November 28, 2026, evening") == datetime(2026, 11, 28, 22, 0, tzinfo=timezone.utc)
    assert parse_clinic_datetime("Saturday, November 28, 2026, in the morning") == datetime(2026, 11, 28, 14, 0, tzinfo=timezone.utc)


def test_parse_anytime_defaults_to_9am_but_specific_window_wins():
    ref = datetime(2026, 12, 30, 12, 58, tzinfo=timezone.utc)  # 7:58 AM Toronto
    # Anytime alone is 9:00 AM Toronto (14:00 UTC in winter).
    assert parse_clinic_datetime("Wednesday, December 30, 2026, anytime") == datetime(2026, 12, 30, 14, 0, tzinfo=timezone.utc)
    assert parse_clinic_datetime("Wednesday, December 30, 2026, any time") == datetime(2026, 12, 30, 14, 0, tzinfo=timezone.utc)
    assert parse_clinic_datetime("today anytime", reference=ref) == datetime(2026, 12, 30, 14, 0, tzinfo=timezone.utc)
    assert parse_clinic_datetime("anytime today", reference=ref) == datetime(2026, 12, 30, 14, 0, tzinfo=timezone.utc)
    # A named window wins over anytime.
    assert parse_clinic_datetime("today anytime morning", reference=ref) == datetime(2026, 12, 30, 14, 0, tzinfo=timezone.utc)
    assert parse_clinic_datetime("today anytime in afternoon", reference=ref) == datetime(2026, 12, 30, 18, 0, tzinfo=timezone.utc)
    assert parse_clinic_datetime("Wednesday, December 30, 2026, anytime in afternoon") == datetime(2026, 12, 30, 18, 0, tzinfo=timezone.utc)
    assert parse_clinic_datetime("anytime afternoon today", reference=ref) == datetime(2026, 12, 30, 18, 0, tzinfo=timezone.utc)
    assert parse_clinic_datetime("today anytime evening", reference=ref) == datetime(2026, 12, 30, 22, 0, tzinfo=timezone.utc)
    # An explicit clock wins over anytime and any named window.
    # "After 2 PM" anchors at the 2 PM window start (19:00 UTC).
    assert parse_clinic_datetime("today anytime after 2 PM", reference=ref) == datetime(2026, 12, 30, 19, 0, tzinfo=timezone.utc)
    assert parse_clinic_datetime("anytime after 2 PM today", reference=ref) == datetime(2026, 12, 30, 19, 0, tzinfo=timezone.utc)
    assert parse_clinic_datetime("Wednesday, December 30, 2026, anytime after 2 PM") == datetime(2026, 12, 30, 19, 0, tzinfo=timezone.utc)
    assert parse_clinic_datetime("today anytime after 2:30 PM", reference=ref) == datetime(2026, 12, 30, 19, 30, tzinfo=timezone.utc)
    assert parse_clinic_datetime("today anytime in the afternoon after 2 PM", reference=ref) == datetime(2026, 12, 30, 19, 0, tzinfo=timezone.utc)
    # "Before/by 2 PM" is a deadline, not a start: anchor at 9 AM Toronto
    # (14:00 UTC) so the task is actioned early, not due at 2 PM.
    assert parse_clinic_datetime("today anytime before 2 PM", reference=ref) == datetime(2026, 12, 30, 14, 0, tzinfo=timezone.utc)
    assert parse_clinic_datetime("anytime before 2 PM today", reference=ref) == datetime(2026, 12, 30, 14, 0, tzinfo=timezone.utc)
    assert parse_clinic_datetime("Wednesday, December 30, 2026, anytime before 2 PM") == datetime(2026, 12, 30, 14, 0, tzinfo=timezone.utc)
    assert parse_clinic_datetime("today anytime by 2 PM", reference=ref) == datetime(2026, 12, 30, 14, 0, tzinfo=timezone.utc)
    # A deadline earlier than 9 AM anchors at that earlier deadline.
    assert parse_clinic_datetime("today anytime before 8 AM", reference=ref) == datetime(2026, 12, 30, 13, 0, tzinfo=timezone.utc)
    # No day given: nothing to anchor to.
    assert parse_clinic_datetime("anytime in afternoon", reference=ref) is None
    assert parse_clinic_datetime("anytime after 2 PM", reference=ref) is None
    assert parse_clinic_datetime("anytime before 2 PM", reference=ref) is None
    # A named window supplies the meridiem for a qualified clock, even
    # without "anytime": "today afternoon after 3" is 3 PM Toronto
    # (20:00 UTC), not the 1 PM afternoon-window start.
    assert parse_clinic_datetime("today afternoon after 3", reference=ref) == datetime(2026, 12, 30, 20, 0, tzinfo=timezone.utc)
    assert parse_clinic_datetime("today afternoon after 3 PM", reference=ref) == datetime(2026, 12, 30, 20, 0, tzinfo=timezone.utc)
    assert parse_clinic_datetime("Wednesday, December 30, 2026, afternoon after 3") == datetime(2026, 12, 30, 20, 0, tzinfo=timezone.utc)
    assert parse_clinic_datetime("today morning after 10", reference=ref) == datetime(2026, 12, 30, 15, 0, tzinfo=timezone.utc)
    assert parse_clinic_datetime("today evening after 6", reference=ref) == datetime(2026, 12, 30, 23, 0, tzinfo=timezone.utc)
    # "Afternoon before 3" anchors at the 1 PM window start, not 3 PM.
    assert parse_clinic_datetime("today afternoon before 3", reference=ref) == datetime(2026, 12, 30, 18, 0, tzinfo=timezone.utc)
    # Today-anytime appointment is due today 9 AM and therefore High.
    due = compute_due_at(
        CallPurpose.APPOINTMENT_REQUEST,
        "today anytime",
        None, None, "2026-12-30T12:58:00Z",
    )
    assert due == datetime(2026, 12, 30, 14, 0, tzinfo=timezone.utc)
    assert compute_task_priority(due, ref) == TaskPriority.HIGH


def test_parse_date_without_deterministic_time_falls_back_to_9am():
    ref = datetime(2026, 12, 30, 12, 58, tzinfo=timezone.utc)  # Wed 7:58 AM Toronto
    nine_today = datetime(2026, 12, 30, 14, 0, tzinfo=timezone.utc)
    # Date only: 9 AM Toronto that date, never midnight.
    assert parse_clinic_datetime("Wednesday, December 30, 2026", reference=ref) == nine_today
    assert parse_clinic_datetime("2026-12-31", reference=ref) == datetime(2026, 12, 31, 14, 0, tzinfo=timezone.utc)
    assert parse_clinic_datetime("12/31/2026", reference=ref) == datetime(2026, 12, 31, 14, 0, tzinfo=timezone.utc)
    # Date with an unparseable/vague time still anchors at 9 AM that date.
    assert parse_clinic_datetime("December 30, 2026 sometime", reference=ref) == nine_today
    assert parse_clinic_datetime("December 30, 2026, time TBD", reference=ref) == nine_today
    assert parse_clinic_datetime("Thursday, December 31, 2026, late in the day", reference=ref) == datetime(2026, 12, 31, 14, 0, tzinfo=timezone.utc)
    assert parse_clinic_datetime("December 30, 2026 at 2", reference=ref) == nine_today  # bare hour is ambiguous
    # Relative day with no usable time resolves against the call, at 9 AM.
    assert parse_clinic_datetime("today", reference=ref) == nine_today
    assert parse_clinic_datetime("today sometime", reference=ref) == nine_today
    assert parse_clinic_datetime("tomorrow whenever", reference=ref) == datetime(2026, 12, 31, 14, 0, tzinfo=timezone.utc)
    assert parse_clinic_datetime("Friday", reference=ref) == datetime(2027, 1, 1, 14, 0, tzinfo=timezone.utc)
    assert parse_clinic_datetime("next Monday", reference=ref) == datetime(2027, 1, 11, 14, 0, tzinfo=timezone.utc)
    # Deterministic times keep precedence over the fallback.
    assert parse_clinic_datetime("December 30, 2026, 2:00 PM", reference=ref) == datetime(2026, 12, 30, 19, 0, tzinfo=timezone.utc)
    assert parse_clinic_datetime("December 30, 2026, 12:00 AM", reference=ref) == datetime(2026, 12, 30, 5, 0, tzinfo=timezone.utc)
    assert parse_clinic_datetime("December 30, 2026 afternoon", reference=ref) == datetime(2026, 12, 30, 18, 0, tzinfo=timezone.utc)
    assert parse_clinic_datetime("today anytime after 2 PM", reference=ref) == datetime(2026, 12, 30, 19, 0, tzinfo=timezone.utc)
    # A qualified clock alone is deterministic: after anchors at the clock,
    # before/by is a deadline and anchors at 9 AM.
    assert parse_clinic_datetime("December 30, 2026 after 2 PM", reference=ref) == datetime(2026, 12, 30, 19, 0, tzinfo=timezone.utc)
    assert parse_clinic_datetime("Thursday, December 31, 2026, late in the day before 4 PM", reference=ref) == datetime(2026, 12, 31, 14, 0, tzinfo=timezone.utc)
    # No date at all: still nothing to anchor to.
    assert parse_clinic_datetime("sometime soon", reference=ref) is None
    # Date-only today appointment is due today 9 AM and therefore High.
    due = compute_due_at(
        CallPurpose.APPOINTMENT_REQUEST,
        "Wednesday, December 30, 2026",
        None, None, "2026-12-30T12:58:00Z",
    )
    assert due == nine_today
    assert compute_task_priority(due, ref) == TaskPriority.HIGH


def test_parse_bare_weekday_against_call_time():
    ref = parse_datetime(THU_CALL)
    # Thursday 13:00 Toronto; Saturday morning is the coming Saturday at 9:00.
    assert parse_clinic_datetime("Saturday morning", reference=ref) == datetime(2026, 11, 28, 14, 0, tzinfo=timezone.utc)
    assert parse_clinic_datetime("tomorrow morning", reference=ref) == datetime(2026, 11, 27, 14, 0, tzinfo=timezone.utc)
    # "next Monday" is the Monday after the coming one.
    assert parse_clinic_datetime("next Monday afternoon", reference=ref) == datetime(2026, 12, 7, 18, 0, tzinfo=timezone.utc)
    # Thursday morning has already passed by 13:00, so it rolls to next week;
    # Thursday evening is still ahead, so it stays today.
    assert parse_clinic_datetime("Thursday morning", reference=ref) == datetime(2026, 12, 3, 14, 0, tzinfo=timezone.utc)
    assert parse_clinic_datetime("Thursday evening", reference=ref) == datetime(2026, 11, 26, 22, 0, tzinfo=timezone.utc)
    assert parse_clinic_datetime("morning") is None
    assert parse_clinic_datetime("Saturday morning") is None  # no call time to resolve against


def test_compute_task_priority_from_due_date():
    # THU_NOW is Thu 2026-11-26 18:00 UTC.
    assert compute_task_priority(datetime(2026, 11, 27, 14, 0, tzinfo=timezone.utc), THU_NOW) == TaskPriority.HIGH  # 20h
    assert compute_task_priority(datetime(2026, 11, 27, 18, 0, tzinfo=timezone.utc), THU_NOW) == TaskPriority.HIGH  # exactly 24h
    assert compute_task_priority(datetime(2026, 11, 27, 19, 0, tzinfo=timezone.utc), THU_NOW) == TaskPriority.MEDIUM  # 25h
    assert compute_task_priority(datetime(2026, 11, 28, 18, 0, tzinfo=timezone.utc), THU_NOW) == TaskPriority.MEDIUM  # exactly 48h
    assert compute_task_priority(datetime(2026, 11, 29, 18, 0, tzinfo=timezone.utc), THU_NOW) == TaskPriority.LOW  # 72h
    assert compute_task_priority(datetime(2026, 11, 26, 12, 0, tzinfo=timezone.utc), THU_NOW) == TaskPriority.HIGH  # overdue
    assert compute_task_priority(None, THU_NOW) == TaskPriority.LOW
    # Emergency is Urgent whatever the due date.
    assert compute_task_priority(datetime(2026, 12, 25, 0, 0, tzinfo=timezone.utc), THU_NOW, is_emergency=True) == TaskPriority.URGENT
    assert compute_task_priority(None, THU_NOW, is_emergency=True) == TaskPriority.URGENT


def test_weekend_bump_monday_due():
    # Aakash Deep case: due Mon 2026-11-30 13:00 Toronto (18:00 UTC).
    due_mon_1pm = datetime(2026, 11, 30, 18, 0, tzinfo=timezone.utc)
    # Thu/Fri: last open day (Sat) has not arrived yet, so no bump.
    assert compute_task_priority(due_mon_1pm, THU_NOW) == TaskPriority.LOW
    fri_now = datetime(2026, 11, 27, 18, 0, tzinfo=timezone.utc)
    assert compute_task_priority(due_mon_1pm, fri_now) == TaskPriority.LOW
    # Sat 13:00 Toronto: 48h out, base Medium -> bumped to High.
    sat_1pm = datetime(2026, 11, 28, 18, 0, tzinfo=timezone.utc)
    assert compute_task_priority(due_mon_1pm, sat_1pm) == TaskPriority.HIGH
    # Sat 09:00 Toronto: 52h out, base Low -> bumped to Medium.
    sat_9am = datetime(2026, 11, 28, 14, 0, tzinfo=timezone.utc)
    assert compute_task_priority(due_mon_1pm, sat_9am) == TaskPriority.MEDIUM


def test_weekend_bump_only_across_a_closed_day():
    sat_1pm = datetime(2026, 11, 28, 18, 0, tzinfo=timezone.utc)
    # Due Tue Dec 1: Monday is open, so no closed day is missed — stays Low.
    assert compute_task_priority(datetime(2026, 12, 1, 18, 0, tzinfo=timezone.utc), sat_1pm) == TaskPriority.LOW
    # Due Sun Nov 29 13:00 Toronto: Sunday itself is closed, last open day
    # is Sat; 28h out, base Medium -> bumped to High.
    assert compute_task_priority(datetime(2026, 11, 29, 18, 0, tzinfo=timezone.utc), datetime(2026, 11, 28, 14, 0, tzinfo=timezone.utc)) == TaskPriority.HIGH
    # Bump never creates Urgent: 24h out on Sat is already High, stays High.
    assert compute_task_priority(datetime(2026, 11, 29, 18, 0, tzinfo=timezone.utc), sat_1pm) == TaskPriority.HIGH
    # Emergency stays Urgent, bump or not.
    assert compute_task_priority(datetime(2026, 11, 30, 18, 0, tzinfo=timezone.utc), sat_1pm, is_emergency=True) == TaskPriority.URGENT


def test_holiday_closure_hours_do_not_count_toward_priority():
    # Monday Dec 28, 2026 9:00 AM Toronto (14:00 UTC), the first open day
    # after the Dec 25-27 Christmas closure. Wed Dec 23 6:57 PM Toronto
    # (23:57 UTC) is ~110 calendar hours out, but excluding the three
    # closed days leaves ~38 hours staff could act in: Medium, not Low.
    due_mon_9am = datetime(2026, 12, 28, 14, 0, tzinfo=timezone.utc)
    wed_evening = datetime(2026, 12, 23, 23, 57, tzinfo=timezone.utc)
    assert compute_task_priority(due_mon_9am, wed_evening) == TaskPriority.MEDIUM
    # A day earlier the effective gap is still beyond 48 hours: Low, so the
    # holiday exclusion does not over-bump far-out appointments.
    tue_evening = datetime(2026, 12, 22, 23, 57, tzinfo=timezone.utc)
    assert compute_task_priority(due_mon_9am, tue_evening) == TaskPriority.LOW
    # Thu Dec 24 is the last open day before the closure: High, so staff
    # see the Monday appointment before they leave for Christmas.
    thu_morning = datetime(2026, 12, 24, 14, 0, tzinfo=timezone.utc)
    assert compute_task_priority(due_mon_9am, thu_morning) == TaskPriority.HIGH
    # Emergency / urgent procedure stay Urgent whatever the closure.
    assert compute_task_priority(due_mon_9am, tue_evening, is_emergency=True) == TaskPriority.URGENT
    assert compute_task_priority(due_mon_9am, tue_evening, is_urgent_procedure=True) == TaskPriority.URGENT


def test_new_year_closure_hours_do_not_count_toward_priority():
    # Saturday Jan 2, 2027 9:00 AM Toronto, after the Jan 1 closure.
    # Wed Dec 30 9:00 AM Toronto is 72 calendar hours out, 48 excluding
    # Jan 1: Medium. Thu Dec 31, the last open day before the closure,
    # bumps it to High.
    due_sat_9am = datetime(2027, 1, 2, 14, 0, tzinfo=timezone.utc)
    wed_morning = datetime(2026, 12, 30, 14, 0, tzinfo=timezone.utc)
    assert compute_task_priority(due_sat_9am, wed_morning) == TaskPriority.MEDIUM
    thu_morning = datetime(2026, 12, 31, 14, 0, tzinfo=timezone.utc)
    assert compute_task_priority(due_sat_9am, thu_morning) == TaskPriority.HIGH


def test_due_at_appointment_request():
    # 1:00 PM clinic time (America/Toronto, EST) is 18:00 UTC.
    assert compute_due_at(
        CallPurpose.APPOINTMENT_REQUEST,
        "Saturday, November 28, 2026, 1:00 PM to 4:00 PM",
        None, None, CALL,
    ) == datetime(2026, 11, 28, 18, 0, tzinfo=timezone.utc)


def test_due_at_part_of_day():
    assert compute_due_at(
        CallPurpose.APPOINTMENT_REQUEST,
        "Saturday, November 28, 2026, morning",
        None, None, CALL,
    ) == datetime(2026, 11, 28, 14, 0, tzinfo=timezone.utc)
    assert compute_due_at(
        CallPurpose.APPOINTMENT_REQUEST,
        "Saturday morning",
        None, None, THU_CALL,
    ) == datetime(2026, 11, 28, 14, 0, tzinfo=timezone.utc)


def test_due_at_reschedule_uses_earlier_date_and_cancellation_uses_existing():
    existing = "Friday, March 6, 2026, 10:00 AM to 11:00 AM"
    expected = datetime(2026, 3, 6, 15, 0, tzinfo=timezone.utc)
    # Existing appointment comes first.
    assert compute_due_at(CallPurpose.RESCHEDULING, "Monday, March 9, 2026, 9:00 AM", existing, None, CALL) == expected
    # Requested new appointment comes first.
    assert compute_due_at(
        CallPurpose.RESCHEDULING,
        "Monday, March 2, 2026, 9:00 AM",
        existing,
        None,
        CALL,
    ) == datetime(2026, 3, 2, 14, 0, tzinfo=timezone.utc)
    # Either date alone is enough.
    assert compute_due_at(CallPurpose.RESCHEDULING, None, existing, None, CALL) == expected
    assert compute_due_at(
        CallPurpose.RESCHEDULING,
        "Monday, March 2, 2026, 9:00 AM",
        None,
        None,
        CALL,
    ) == datetime(2026, 3, 2, 14, 0, tzinfo=timezone.utc)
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


def test_urgent_procedure_keywords():
    assert is_urgent_procedure("tooth extraction", "cleaning") is True
    assert is_urgent_procedure("दांत निकालना (tooth extraction)", None) is True
    assert is_urgent_procedure("दांत निकालना", None) is True
    assert is_urgent_procedure("swelling in the cheek", None) is True
    assert is_urgent_procedure("cleaning", "cleaning") is False
    assert is_urgent_procedure("mild toothache", None) is False
    assert is_urgent_procedure(None, None) is False


def test_urgent_procedure_priority_whatever_the_due_date():
    far_out = datetime(2026, 12, 25, 0, 0, tzinfo=timezone.utc)
    assert compute_task_priority(far_out, THU_NOW, is_urgent_procedure=True) == TaskPriority.URGENT
    assert compute_task_priority(None, THU_NOW, is_urgent_procedure=True) == TaskPriority.URGENT
    assert compute_task_priority(far_out, THU_NOW) == TaskPriority.LOW


def test_follow_up_action_formats_iso_timestamps():
    assert build_follow_up_action(
        CallPurpose.APPOINTMENT_REQUEST, "Cleaning", "2026-11-28T14:00:00-05:00", None, None, "x"
    ) == "Contact the patient to arrange a cleaning appointment for Saturday, November 28, 2026, 2:00 PM."
    # Free text passes through unchanged.
    assert build_follow_up_action(CallPurpose.APPOINTMENT_REQUEST, "Cleaning", "Friday", None, None, "x") == \
        "Contact the patient to arrange a cleaning appointment for Friday."
    assert format_time_for_display("5pm") == "5pm"
    assert format_time_for_display("") == ""
    assert format_time_for_display(None) == ""


def test_general_inquiry_follow_up_only_when_question_unanswered():
    answered = get_business_decision(
        CallPurpose.GENERAL_INQUIRY, None, None, CALL, unanswered_question=""
    )
    unanswered = get_business_decision(
        CallPurpose.GENERAL_INQUIRY, None, None, CALL,
        unanswered_question="Do you offer sedation?",
    )
    assert answered.requires_follow_up is False
    assert unanswered.requires_follow_up is True
    assert unanswered.follow_up_reason == messages.UNANSWERED_QUESTION_REASON
    assert build_follow_up_action(
        CallPurpose.GENERAL_INQUIRY, None, None, None, None, "x",
        unanswered_question="Do you offer sedation?",
    ) == "Contact the patient to answer their unanswered question: Do you offer sedation?"


def test_secondary_preference_in_task_and_summary_primary_drives_due():
    primary = "2026-12-28T09:00:00-05:00"
    secondary = "Tuesday, December 29, 2026, after 3:00 PM"
    assert build_follow_up_action(
        CallPurpose.APPOINTMENT_REQUEST, "Cleaning", primary, None, None, "x",
        secondary_preferred_appointment=secondary,
    ) == (
        "Contact the patient to arrange a cleaning appointment for "
        "Monday, December 28, 2026, 9:00 AM. "
        "Alternative preference: Tuesday, December 29, 2026, after 3:00 PM."
    )
    assert build_follow_up_action(
        CallPurpose.RESCHEDULING, None, primary, None, "Friday", "x",
        secondary_preferred_appointment=secondary,
    ).endswith("Alternative preference: Tuesday, December 29, 2026, after 3:00 PM.")
    summary = build_call_summary(
        CallPurpose.APPOINTMENT_REQUEST, PatientType.EXISTING_PATIENT, primary, secondary
    )
    assert "Preferred: Monday, December 28, 2026, 9:00 AM." in summary
    assert "Alternative preference: Tuesday, December 29, 2026, after 3:00 PM." in summary
    # Due date remains the primary preference.
    due = compute_due_at(CallPurpose.APPOINTMENT_REQUEST, primary, None, None, CALL)
    assert due is not None and due.day == 28
    # Duplicate secondary is not repeated; absent secondary changes nothing.
    assert "Alternative" not in build_follow_up_action(
        CallPurpose.APPOINTMENT_REQUEST, "Cleaning", primary, None, None, "x",
        secondary_preferred_appointment=primary,
    )


def test_same_day_staff_message_is_urgent_due_at_appointment():
    # Rajeshri case: call Thu Dec 24, 2026 12:28 PM Toronto, appointment 12:30 PM.
    started = "2026-12-24T17:28:18Z"
    existing = "2026-12-24T12:30:00-05:00"
    due = compute_due_at(CallPurpose.STAFF_MESSAGE, None, existing, None, started)
    assert due == datetime(2026, 12, 24, 17, 30, tzinfo=timezone.utc)
    from app.domain.call_rules import is_time_sensitive_staff_message
    assert is_time_sensitive_staff_message(CallPurpose.STAFF_MESSAGE, existing, started) is True
    assert compute_task_priority(due, datetime(2026,12,24,17,28,tzinfo=timezone.utc), is_time_sensitive=True) == TaskPriority.URGENT
    # Structured detail empty (as in live call): summary still names today's appointment.
    assert build_call_summary(CallPurpose.STAFF_MESSAGE, PatientType.EXISTING_PATIENT, existing_appointment=existing, started_at=started) == \
        "Existing patient leaving a message about their appointment on Thursday, December 24, 2026, 12:30 PM."
    assert build_follow_up_action(CallPurpose.STAFF_MESSAGE, None, None, None, existing, "x", started_at=started) == \
        "Inform clinic staff immediately about the patient's message regarding their appointment on Thursday, December 24, 2026, 12:30 PM."
    # When structured detail does say running late, wording is explicit.
    assert "running late" in build_call_summary(CallPurpose.STAFF_MESSAGE, PatientType.EXISTING_PATIENT, existing_appointment=existing, message_detail="running late", started_at=started)
    assert "running late" in build_follow_up_action(CallPurpose.STAFF_MESSAGE, None, None, None, existing, "x", message_detail="running late", started_at=started)


def test_staff_message_about_future_appointment_stays_generic():
    started = "2026-12-24T17:28:18Z"
    existing = "2026-12-29T12:30:00-05:00"
    from app.domain.call_rules import is_time_sensitive_staff_message
    assert is_time_sensitive_staff_message(CallPurpose.STAFF_MESSAGE, existing, started) is False
    assert compute_due_at(CallPurpose.STAFF_MESSAGE, None, existing, None, started) is None
    assert build_call_summary(CallPurpose.STAFF_MESSAGE, PatientType.EXISTING_PATIENT, existing_appointment=existing, started_at=started) == \
        "Caller leaving a message for clinic staff."


def test_running_late_expected_arrival_in_summary_and_action():
    started = "2026-12-24T17:28:18Z"
    existing = "2026-12-24T12:30:00-05:00"
    summary = build_call_summary(
        CallPurpose.STAFF_MESSAGE, PatientType.EXISTING_PATIENT,
        existing_appointment=existing, message_detail="running late, about 15 minutes",
        started_at=started, expected_arrival="around 12:50 PM",
    )
    assert summary == (
        "Existing patient running late for their appointment on "
        "Thursday, December 24, 2026, 12:30 PM. Expected arrival: around 12:50 PM."
    )
    action = build_follow_up_action(
        CallPurpose.STAFF_MESSAGE, None, None, None, existing, "x",
        message_detail="running late", started_at=started,
        expected_arrival="2026-12-24T12:50:00-05:00",
    )
    assert action.endswith(
        "Expected arrival: Thursday, December 24, 2026, 12:50 PM."
    )
    # No expected arrival stated: nothing invented.
    assert "Expected arrival" not in build_call_summary(
        CallPurpose.STAFF_MESSAGE, PatientType.EXISTING_PATIENT,
        existing_appointment=existing, message_detail="running late",
        started_at=started,
    )
