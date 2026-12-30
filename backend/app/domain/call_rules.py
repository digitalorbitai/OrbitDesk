"""Pure business rules for Vapi end-of-call reports (no I/O).

Ported from the original Next.js webhook route. Keep these rules in step with
what the clinic/compliance owners have approved.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone, tzinfo
from typing import Any, Final
from zoneinfo import ZoneInfo

from dateutil import parser as date_parser

from app.core.constants import (
    HIGH_PRIORITY_WINDOW_SECONDS,
    OFFICE_CLOSED_DATES,
    OFFICE_CLOSED_WEEKDAYS,
    OFFICE_HOLIDAY_MONTH_DAYS,
    REPORTING_TIME_ZONE,
    URGENT_APPOINTMENT_WINDOW_HOURS,
    URGENT_APPOINTMENT_WINDOW_SECONDS,
)
from app.domain import messages
from app.domain.enums import (
    CallbackConsentStatus,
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


# Part of day -> start of that window, clinic-local. Used when the patient
# gives a day but no clock time ("Friday, November 27, 2026, morning").
# Matches the "first timestamp" rule used for time ranges.
PART_OF_DAY_STARTS: dict[str, time] = {
    "morning": time(9, 0),
    "afternoon": time(13, 0),
    "evening": time(17, 0),
    "noon": time(12, 0),
    "midday": time(12, 0),
    "anytime": time(9, 0),
}

_WEEKDAYS = {
    "monday": 0,
    "tuesday": 1,
    "wednesday": 2,
    "thursday": 3,
    "friday": 4,
    "saturday": 5,
    "sunday": 6,
}

_PART_OF_DAY_RE = re.compile(
    r"^(.*?)(?:,?\s*(?:in\s+the\s+)?(morning|afternoon|evening|noon|midday|any\s*time))\s*$",
    re.IGNORECASE,
)
_ANYTIME_RE = re.compile(r"\bany\s*time\b", re.IGNORECASE)
_SPECIFIC_PART_OF_DAY_RE = re.compile(
    r"\b(morning|afternoon|evening|noon|midday)\b", re.IGNORECASE
)
_EXPLICIT_CLOCK_RE = re.compile(
    r"\b(after|before|by|around|at)?\s*(\d{1,2})(?::(\d{2}))?\s*(a\.?m\.?|p\.?m\.?)\b",
    re.IGNORECASE,
)
_QUALIFIED_CLOCK_RE = re.compile(
    r"\b(after|before|by|around|at)\s+(\d{1,2})(?::(\d{2}))?\s*(a\.?m\.?|p\.?m\.?)?\b",
    re.IGNORECASE,
)
_EXPLICIT_DATE_RE = re.compile(
    r"(january|february|march|april|may|june|july|august|september|october|november|december"
    r"|jan|feb|mar|apr|jun|jul|aug|sep|sept|oct|nov|dec)\b|\b\d{4}\b|\b\d{1,2}/\d{1,2}\b",
    re.IGNORECASE,
)
_RELATIVE_DAY_RE = re.compile(
    r"^(?:(next)\s+)?(today|tomorrow|monday|tuesday|wednesday|thursday|friday|saturday|sunday)\s*$",
    re.IGNORECASE,
)
_RELATIVE_DAY_SEARCH_RE = re.compile(
    r"\b(?:(next)\s+)?(today|tomorrow|monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b",
    re.IGNORECASE,
)
# A clock the caller actually stated: "2 PM", "14:00", or an ISO time.
# A bare hour ("at 2") is ambiguous and deliberately does not count.
_DETERMINISTIC_CLOCK_RE = re.compile(
    r"\b\d{1,2}:\d{2}(?::\d{2})?\s*(?:a\.?m\.?|p\.?m\.?)?\b"
    r"|\b\d{1,2}\s*(?:a\.?m\.?|p\.?m\.?)\b"
    r"|T\d{2}:\d{2}",
    re.IGNORECASE,
)
_EXPLICIT_DATE_SEARCH_RES = (
    re.compile(r"\b\d{4}-\d{1,2}-\d{1,2}\b"),
    re.compile(
        r"\b(?:january|february|march|april|may|june|july|august|september|"
        r"october|november|december|jan|feb|mar|apr|jun|jul|aug|sep|sept|"
        r"oct|nov|dec)\.?\s+\d{1,2}(?:st|nd|rd|th)?(?:,?\s+\d{4})?\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b\d{1,2}(?:st|nd|rd|th)?\s+(?:january|february|march|april|may|"
        r"june|july|august|september|october|november|december|jan|feb|mar|"
        r"apr|jun|jul|aug|sep|sept|oct|nov|dec)\.?(?:,?\s+\d{4})?\b",
        re.IGNORECASE,
    ),
    re.compile(r"\b\d{1,2}/\d{1,2}(?:/\d{2,4})?\b"),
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


def normalize_callback_consent(value: Any) -> CallbackConsentStatus:
    """Map free text to CallbackConsentStatus; unknown means not asked."""
    try:
        return CallbackConsentStatus((as_text(value) or "").lower())
    except ValueError:
        return CallbackConsentStatus.NOT_ASKED


def normalize_phone_number(value: Any) -> str | None:
    """Return a canonical E.164-like phone number, or None if invalid.

    Structured output carries the final callback number. This is only a
    safety net for model formatting/copying errors: punctuation is removed,
    a leading international ``00`` becomes ``+``, and North American
    10-digit numbers gain the ``+1`` country code. Extensions and partial
    numbers are rejected rather than stored as if usable.
    """
    text = as_text(value)
    if not text:
        return None
    compact = re.sub(r"[\s().-]", "", text)
    if compact.startswith("00"):
        compact = "+" + compact[2:]
    if re.fullmatch(r"\+[1-9]\d{7,14}", compact):
        return compact
    if re.fullmatch(r"[2-9]\d{9}", compact):
        return "+1" + compact
    if re.fullmatch(r"1[2-9]\d{9}", compact):
        return "+" + compact
    return None


def resolve_patient_phone(structured_phone: Any, vapi_caller_number: Any) -> str | None:
    """Resolve the one stored callback number.

    A valid structured-output ``patientPhone`` is final, including when it
    differs from caller ID (the caller supplied an alternate). Only an
    empty/invalid structured value falls back to the raw Vapi number.
    """
    return normalize_phone_number(structured_phone) or normalize_phone_number(vapi_caller_number)


def _reference_in_tz(reference: datetime | None, tz: tzinfo) -> datetime | None:
    """Reference instant (the call time) in `tz`, for weekday resolution."""
    if reference is None:
        return None
    if reference.tzinfo is None:
        return reference.replace(tzinfo=tz)
    return reference.astimezone(tz)


def _resolve_relative_day(date_text: str, ref: datetime, start: time, tz: tzinfo) -> datetime | None:
    """Resolve "saturday" / "tomorrow" / "next monday" against the call time.

    A bare weekday is its next occurrence; "next <weekday>" is the one after
    that. A weekday named for today whose window has already passed rolls to
    next week. "today"/"tomorrow" are literal, even if the window has passed.
    """
    match = _RELATIVE_DAY_RE.match(date_text.strip())
    if not match:
        return None
    next_week, word = bool(match.group(1)), match.group(2).lower()
    if word == "today":
        day = ref.date()
    elif word == "tomorrow":
        day = ref.date() + timedelta(days=1)
    else:
        day = ref.date() + timedelta(days=(_WEEKDAYS[word] - ref.weekday()) % 7)
        if next_week:
            day += timedelta(days=7)
    resolved = datetime.combine(day, start, tzinfo=tz)
    if word not in ("today", "tomorrow") and not next_week and resolved <= ref:
        resolved += timedelta(days=7)
    return resolved


def _parse_part_of_day(text: str, default_tz: tzinfo, reference: datetime | None) -> datetime | None:
    """Parse "<date>, morning/afternoon/evening" and bare "saturday morning".

    The date in the string wins when one is present ("Friday, November 27,
    2026, morning" -> that Friday at 9:00). Otherwise the weekday is resolved
    against the call time.
    """
    text = text.strip()
    explicit_start: time | None = None
    specific = _SPECIFIC_PART_OF_DAY_RE.search(text)
    clock = _QUALIFIED_CLOCK_RE.search(text) or _EXPLICIT_CLOCK_RE.search(text)
    if _ANYTIME_RE.search(text) or (specific and clock):
        # Precedence: explicit clock > named window > anytime alone.
        # "anytime after 2 PM" anchors at 2:00 PM (window start).
        # "afternoon after 3" anchors at 3:00 PM (meridiem from the window).
        # "anytime before/by 2 PM" is a deadline, not a start: anchor at
        # the window start (9:00 AM for anytime alone) so the task is
        # actioned early, never at the deadline itself (or at the deadline
        # when it is earlier than the window start).
        # "anytime in afternoon" -> 1:00 PM; "anytime" alone -> 9:00 AM.
        # The original phrase is preserved elsewhere for display.
        cleaned = text
        if clock:
            qualifier = (clock.group(1) or "").lower()
            hour = int(clock.group(2)) % 12
            meridiem = (clock.group(4) or "").lower()
            if not meridiem and specific:
                meridiem = (
                    "am"
                    if specific.group(1).lower() == "morning"
                    else "pm"
                )
            if meridiem.startswith("p"):
                hour += 12
            clock_time = time(hour, int(clock.group(3) or 0))
            window_start = (
                PART_OF_DAY_STARTS[specific.group(1).lower()]
                if specific
                else time(9, 0)
            )
            explicit_start = (
                min(window_start, clock_time)
                if qualifier in ("before", "by")
                else clock_time
            )
            cleaned = cleaned[: clock.start()] + " " + cleaned[clock.end() :]
            cleaned = _ANYTIME_RE.sub(" ", cleaned)
            if specific:
                cleaned = _SPECIFIC_PART_OF_DAY_RE.sub(" ", cleaned, count=1)
            part = "anytime"
        elif specific:
            part = specific.group(1).lower()
            cleaned = _ANYTIME_RE.sub(" ", cleaned)
            cleaned = _SPECIFIC_PART_OF_DAY_RE.sub(" ", cleaned, count=1)
        else:
            part = "anytime"
            cleaned = _ANYTIME_RE.sub(" ", cleaned)
        cleaned = re.sub(r"\b(?:in\s+the|in|on)\b", " ", cleaned, flags=re.IGNORECASE)
        date_text = re.sub(r"\s+", " ", cleaned).strip(" ,")
    else:
        match = _PART_OF_DAY_RE.match(text)
        if not match:
            return None
        date_text = match.group(1).strip()
        part = re.sub(r"\s+", "", match.group(2).lower())
    start = explicit_start or PART_OF_DAY_STARTS[part]
    if date_text and _EXPLICIT_DATE_RE.search(date_text):
        try:
            day = date_parser.parse(date_text)
        except (ValueError, OverflowError, TypeError):
            return None
        return datetime.combine(day.date(), start, tzinfo=default_tz)
    ref = _reference_in_tz(reference, default_tz)
    if ref is None:
        return None
    return _resolve_relative_day(date_text, ref, start, default_tz)


def parse_datetime(
    value: str | None,
    default_tz: tzinfo = timezone.utc,
    reference: datetime | None = None,
) -> datetime | None:
    """Lenient parse. Time ranges keep their first timestamp; a trailing part
    of day ("morning") resolves to the start of that window, with a bare
    weekday resolved against `reference` (the call time). Values without a
    timezone are read in `default_tz` (UTC unless stated)."""
    if not value:
        return None
    first = value.split(" to ", 1)[0].strip()
    if not first:
        return None
    if _ANYTIME_RE.search(first):
        parsed = _parse_part_of_day(first, default_tz, reference)
    else:
        try:
            parsed = date_parser.parse(first)
        except (ValueError, OverflowError, TypeError):
            parsed = _parse_part_of_day(first, default_tz, reference)
    if parsed is None:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=default_tz)
    return parsed


def _has_deterministic_time(text: str) -> bool:
    """Whether the phrase states a usable time/window, rather than only a date."""
    return bool(
        _DETERMINISTIC_CLOCK_RE.search(text)
        or _ANYTIME_RE.search(text)
        or _SPECIFIC_PART_OF_DAY_RE.search(text)
    )


def _fallback_date(text: str, tz: tzinfo, reference: datetime | None) -> date | None:
    """Extract only the calendar date from a phrase whose time is unusable.

    Explicit dates win over a weekday named alongside them. Relative days
    and bare weekdays resolve against the call time. A month/day with no
    year is read in the call year, rolling to next year once it has passed.
    """
    ref = _reference_in_tz(reference, tz)
    for pattern in _EXPLICIT_DATE_SEARCH_RES:
        match = pattern.search(text)
        if not match:
            continue
        try:
            parsed = date_parser.parse(
                match.group(0),
                default=datetime(ref.year if ref else 2000, 1, 1),
            )
        except (ValueError, OverflowError, TypeError):
            continue
        day = parsed.date()
        if ref is not None and not re.search(r"\b\d{4}\b", match.group(0)):
            if day < ref.date():
                try:
                    day = day.replace(year=day.year + 1)
                except ValueError:  # Feb 29 into a non-leap year
                    day = day.replace(year=day.year + 1, day=28)
        return day
    match = _RELATIVE_DAY_SEARCH_RE.search(text)
    if not match or ref is None:
        return None
    resolved = _resolve_relative_day(match.group(0), ref, time(9, 0), tz)
    return resolved.date() if resolved else None


def _qualified_clock_start(text: str) -> time | None:
    """Start anchor for a qualified clock with no window/anytime wording.

    "after 2 PM" anchors at 2 PM; "before/by 4 PM" is a deadline, so it
    anchors at 9 AM (or the deadline itself when earlier), matching the
    anytime rules. Only a stated meridiem counts as deterministic here.
    """
    clock = _EXPLICIT_CLOCK_RE.search(text)
    if not clock or not clock.group(1):
        return None
    hour = int(clock.group(2)) % 12
    if clock.group(4).lower().startswith("p"):
        hour += 12
    clock_time = time(hour, int(clock.group(3) or 0))
    if clock.group(1).lower() in ("before", "by"):
        return min(time(9, 0), clock_time)
    return clock_time


def parse_clinic_datetime(value: str | None, reference: datetime | None = None) -> datetime | None:
    """Parse a time the patient gave in clinic-local time, returned in UTC.

    Fallback (Saket, 2026-12-30): when a date is parseable but no
    deterministic time can be, the due anchor is that date at 9:00 AM
    Toronto instead of midnight or no due date at all. Explicit clocks,
    named windows and anytime keep their existing precedence.
    """
    tz = ZoneInfo(REPORTING_TIME_ZONE)
    parsed = parse_datetime(value, default_tz=tz, reference=reference)
    first = (value or "").split(" to ", 1)[0].strip()
    if parsed is not None and _has_deterministic_time(first):
        return parsed.astimezone(timezone.utc)
    day = _fallback_date(first, tz, reference)
    if day is None and parsed is not None:
        day = parsed.astimezone(tz).date()
    if day is None:
        return None
    start = _qualified_clock_start(first) or time(9, 0)
    return datetime.combine(day, start, tzinfo=tz).astimezone(timezone.utc)


def format_time_for_display(value: str | None) -> str:
    """Human-readable clinic-local time for task text. ISO 8601 values
    (what the agent now returns) render as 'Saturday, November 28, 2026,
    2:00 PM'; anything else passes through unchanged."""
    text = (value or "").strip()
    if not text:
        return ""
    try:
        parsed = date_parser.isoparse(text)
    except (ValueError, TypeError):
        return text
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=ZoneInfo(REPORTING_TIME_ZONE))
    local = parsed.astimezone(ZoneInfo(REPORTING_TIME_ZONE))
    return local.strftime("%A, %B %-d, %Y, %-I:%M %p")


def compute_duration_seconds(started_at: str | None, ended_at: str | None) -> int | None:
    start = parse_datetime(started_at)
    end = parse_datetime(ended_at)
    if start is None or end is None or end < start:
        return None
    return round((end - start).total_seconds())


# Reasons/services the clinic treats as Urgent whatever the due date.
# Matched case-insensitively as substrings of the reason for visit or the
# service requested, in English and Hindi (the agent takes calls in both).
URGENT_PROCEDURE_KEYWORDS: Final = frozenset(
    {
        "extraction",
        "wisdom tooth",
        "severe pain",
        "swelling",
        "swollen",
        "abscess",
        "infection",
        "bleeding",
        "broken tooth",
        "knocked out",
        "chipped tooth",
        "trauma",
        "injury",
        "accident",
        "दांत निकालना",
        "सूजन",
    }
)


def is_urgent_procedure(reason_for_visit: str | None, service_requested: str | None) -> bool:
    """Whether the reason/service is an urgent procedure."""
    text = f"{reason_for_visit or ''} {service_requested or ''}".lower()
    return any(keyword in text for keyword in URGENT_PROCEDURE_KEYWORDS)


_RUNNING_LATE_KEYWORDS: Final = (
    "running late", "will be late", "is late", "delayed", "delay",
)


def mentions_running_late(*texts: str | None) -> bool:
    """Whether structured detail explicitly says the patient is late."""
    text = " ".join(t or "" for t in texts).lower()
    return any(keyword in text for keyword in _RUNNING_LATE_KEYWORDS)


def is_time_sensitive_staff_message(
    call_purpose: str | None,
    existing_appointment: str | None,
    started_at: str | None,
) -> bool:
    """Staff message about an appointment on the same clinic-local day.

    A same-day message (running late, parking, arrival) is only useful if
    staff see it before the appointment, so it is Urgent and due at the
    appointment time. Structured output may not carry the message detail
    itself; the same-day existing appointment is the reliable signal.
    """
    if call_purpose != CallPurpose.STAFF_MESSAGE:
        return False
    call_time = parse_datetime(started_at)
    appointment = parse_clinic_datetime(existing_appointment, reference=call_time)
    if call_time is None or appointment is None:
        return False
    tz = ZoneInfo(REPORTING_TIME_ZONE)
    return appointment.astimezone(tz).date() == call_time.astimezone(tz).date()


def _bump_one_tier(priority: TaskPriority) -> TaskPriority:
    """One tier up, capped at High: Low -> Medium, Medium -> High. Urgent
    is emergency/procedure-only, so a bump never creates it."""
    return {
        TaskPriority.LOW: TaskPriority.MEDIUM,
        TaskPriority.MEDIUM: TaskPriority.HIGH,
    }.get(priority, priority)


def _is_holiday_closure(day: date) -> bool:
    """A full-day holiday closure: a recurring holiday or a confirmed
    one-off closed date. Regular closed weekdays (Sunday) are not holiday
    closures; they keep their existing weekend-bump behaviour."""
    return (day.month, day.day) in OFFICE_HOLIDAY_MONTH_DAYS or day in OFFICE_CLOSED_DATES


def _is_office_closed_date(day: date) -> bool:
    """Any day the front desk is not in: closed weekday or holiday closure."""
    return day.weekday() in OFFICE_CLOSED_WEEKDAYS or _is_holiday_closure(day)


def _local(value: datetime, tz: tzinfo) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc).astimezone(tz)
    return value.astimezone(tz)


def _effective_seconds_until_due(due_at: datetime, now: datetime) -> float:
    """Seconds until due, excluding time that falls on holiday closures.

    Staff cannot act while the clinic is closed for a holiday, so those
    hours do not count toward the 24/48-hour priority windows. Example:
    Wed Dec 23, 2026 evening to a Mon Dec 28, 9:00 AM appointment is about
    110 calendar hours, but Dec 25-27 are closed, leaving about 38 hours
    in which staff could act — Medium, not Low. Regular Sundays are not
    subtracted here; the weekend bump below handles them as before.
    Overdue tasks keep their (negative) calendar delta, so they stay High.
    Dates are clinic-local (America/Toronto)."""
    delta = (due_at - now).total_seconds()
    if delta <= 0:
        return delta
    tz = ZoneInfo(REPORTING_TIME_ZONE)
    now_local = _local(now, tz)
    due_local = _local(due_at, tz)
    excluded = 0.0
    day = now_local.date()
    while day <= due_local.date():
        if _is_holiday_closure(day):
            day_start = datetime.combine(day, time.min, tzinfo=tz)
            day_end = day_start + timedelta(days=1)
            overlap_start = max(now_local, day_start)
            overlap_end = min(due_local, day_end)
            if overlap_end > overlap_start:
                excluded += (overlap_end - overlap_start).total_seconds()
        day += timedelta(days=1)
    return delta - excluded


def _apply_closed_day_bump(
    base: TaskPriority, due_at: datetime, now: datetime
) -> TaskPriority:
    """Closed-day bump (weekend rule agreed 2026-11-26, extended to holiday
    closures 2026-12-23): a task whose due date falls on, or just after, a
    closed day would otherwise escalate while nobody is in the office to
    see it — e.g. due Monday 1:00 PM, it turns High on Sunday 1:00 PM, but
    the first staff who see it are Monday 9:00 AM, four hours before the
    appointment. So on the last open day before the due date (Saturday, for
    a Monday due date; Dec 24, for a Monday Dec 28 due date after the
    Dec 25-27 Christmas closure) the priority is bumped one tier, so staff
    can act while they are still in. No bump before that last open day, and
    no bump when no closed day sits between it and the due date (e.g. a
    Tuesday due date: Monday is open, so nothing is missed).
    Dates are clinic-local (America/Toronto)."""
    if base in (TaskPriority.URGENT, TaskPriority.HIGH):
        return base
    tz = ZoneInfo(REPORTING_TIME_ZONE)
    due_date = _local(due_at, tz).date()
    now_date = _local(now, tz).date()
    if now_date >= due_date:
        return base
    last_open = due_date - timedelta(days=1)
    while _is_office_closed_date(last_open):
        last_open -= timedelta(days=1)
    closed_day_before_due = (
        _is_office_closed_date(due_date)
        or (due_date - last_open).days > 1
    )
    if not closed_day_before_due or now_date < last_open:
        return base
    return _bump_one_tier(base)


def compute_task_priority(
    due_at: datetime | None,
    now: datetime,
    is_emergency: bool = False,
    is_urgent_procedure: bool = False,
    is_time_sensitive: bool = False,
) -> TaskPriority:
    """The follow-up task's priority, from its due date at the moment of the
    read. Emergency calls, urgent procedures and same-day staff messages are Urgent, whatever the due
    date. Otherwise due within 24 hours (including overdue) is High, 24-48
    hours is Medium, beyond 48 hours is Low, and no due date is Low. Hours
    that fall on a holiday closure do not count toward those windows, so
    an appointment on the first open day after a closure is not Low solely
    because of the calendar gap. Recomputed on every dashboard pull so the
    queue re-sorts itself as deadlines approach. On the last open day
    before a due date that falls
    on or just after a closed day, the priority is bumped one tier (Low ->
    Medium, Medium -> High) so staff see it before the closed-day gap.
    This one function is used both for the snapshot stored by the webhook
    and for the live derivation on dashboard reads, so both agree."""
    if is_emergency or is_urgent_procedure or is_time_sensitive:
        return TaskPriority.URGENT
    if due_at is None:
        return TaskPriority.LOW
    delta = _effective_seconds_until_due(due_at, now)
    if delta <= HIGH_PRIORITY_WINDOW_SECONDS:
        base = TaskPriority.HIGH
    elif delta <= URGENT_APPOINTMENT_WINDOW_SECONDS:
        base = TaskPriority.MEDIUM
    else:
        base = TaskPriority.LOW
    return _apply_closed_day_bump(base, due_at, now)


# ------------------------------------------------------------ text builders --
def build_call_summary(
    call_purpose: str | None,
    patient_type: str | None,
    preferred_appointment: str | None = None,
    secondary_preferred_appointment: str | None = None,
    existing_appointment: str | None = None,
    message_detail: str | None = None,
    started_at: str | None = None,
    expected_arrival: str | None = None,
) -> str:
    patient = messages.PATIENT_LABEL.get(patient_type, messages.DEFAULT_PATIENT_LABEL)
    if is_time_sensitive_staff_message(call_purpose, existing_appointment, started_at):
        template = (
            messages.STAFF_MESSAGE_RUNNING_LATE_SUMMARY
            if mentions_running_late(message_detail)
            else messages.STAFF_MESSAGE_TODAY_SUMMARY
        )
        summary = template.format(
            patient=patient, time=format_time_for_display(existing_appointment)
        )
        arrival = (expected_arrival or "").strip()
        if arrival:
            summary += messages.EXPECTED_ARRIVAL.format(
                time=format_time_for_display(arrival)
            )
        return summary
    template = messages.SUMMARY_TEMPLATE.get(call_purpose, messages.DEFAULT_SUMMARY)
    summary = template.format(patient=patient)
    # Appointment summaries carry both preferences so front desk sees the
    # alternative without opening the transcript. Due date/priority logic
    # still uses the primary preference only.
    if call_purpose in (
        CallPurpose.APPOINTMENT_REQUEST,
        CallPurpose.RESCHEDULING,
        CallPurpose.CANCELLATION,
    ):
        primary = (preferred_appointment or "").strip()
        secondary = (secondary_preferred_appointment or "").strip()
        if primary:
            template = (
                messages.CANCEL_REBOOK_PREFERENCE
                if call_purpose == CallPurpose.CANCELLATION
                else messages.SUMMARY_PREFERENCE
            )
            summary += template.format(time=format_time_for_display(primary))
        if secondary and secondary != primary:
            summary += messages.ALTERNATIVE_PREFERENCE.format(
                time=format_time_for_display(secondary)
            )
    return summary


def build_follow_up_action(
    call_purpose: str | None,
    service_requested: str | None,
    preferred_appointment: str | None,
    preferred_callback_time: str | None,
    existing_appointment: str | None,
    suggested_action: str,
    unanswered_question: str | None = None,
    secondary_preferred_appointment: str | None = None,
    message_detail: str | None = None,
    started_at: str | None = None,
    expected_arrival: str | None = None,
) -> str:
    service = (service_requested or "").strip()
    appointment = (preferred_appointment or "").strip()
    secondary = (secondary_preferred_appointment or "").strip()
    alternative = (
        messages.ALTERNATIVE_PREFERENCE.format(time=format_time_for_display(secondary))
        if secondary and secondary != appointment
        else ""
    )
    existing = (existing_appointment or "").strip()
    callback = (preferred_callback_time or "").strip()

    if call_purpose == CallPurpose.APPOINTMENT_REQUEST:
        what = (
            messages.APPOINTMENT_WITH_SERVICE.format(service=service.lower())
            if service
            else messages.APPOINTMENT_GENERIC
        )
        when = messages.FOR_TIME.format(time=format_time_for_display(appointment)) if appointment else ""
        return messages.ARRANGE_APPOINTMENT.format(what=what, when=when) + alternative

    if call_purpose == CallPurpose.RESCHEDULING:
        text = messages.RESCHEDULE_BASE
        if existing:
            text += messages.CURRENTLY_SCHEDULED_FOR.format(time=format_time_for_display(existing))
        if appointment:
            text += messages.RESCHEDULE_TO.format(time=format_time_for_display(appointment))
        return text + "." + alternative

    if call_purpose == CallPurpose.CANCELLATION:
        text = messages.CANCEL_BASE
        if existing:
            text += messages.SCHEDULED_FOR.format(time=format_time_for_display(existing))
        text += "."
        if appointment:
            text += messages.CANCEL_REBOOK_ACTION.format(
                time=format_time_for_display(appointment)
            )
            text += alternative
        return text

    if call_purpose == CallPurpose.CALLBACK_REQUEST:
        at = messages.CALLBACK_AT.format(time=format_time_for_display(callback)) if callback else ""
        return messages.CALLBACK.format(at=at)

    if call_purpose == CallPurpose.EMERGENCY:
        return messages.EMERGENCY_ACTION
    if call_purpose == CallPurpose.STAFF_MESSAGE:
        if is_time_sensitive_staff_message(call_purpose, existing, started_at):
            template = (
                messages.STAFF_MESSAGE_RUNNING_LATE_ACTION
                if mentions_running_late(message_detail, service_requested)
                else messages.STAFF_MESSAGE_TODAY_ACTION
            )
            action = template.format(time=format_time_for_display(existing))
            arrival = (expected_arrival or "").strip()
            if arrival:
                action += messages.EXPECTED_ARRIVAL.format(
                    time=format_time_for_display(arrival)
                )
            return action
        return messages.STAFF_MESSAGE_ACTION
    if call_purpose == CallPurpose.BILLING:
        return messages.BILLING_ACTION
    if call_purpose == CallPurpose.GENERAL_INQUIRY and (unanswered_question or "").strip():
        return messages.UNANSWERED_QUESTION_ACTION.format(question=unanswered_question.strip())

    return suggested_action or messages.DEFAULT_ACTION


# --------------------------------------------------------------- decisions --
@dataclass(frozen=True)
class BusinessDecision:
    """What the webhook does with a call. Priority is deliberately absent:
    there is one priority, the follow-up task's, derived from its due date
    (see compute_task_priority) at write time and live at dashboard reads."""

    requires_follow_up: bool
    follow_up_reason: str | None
    suggested_action: str


_EMERGENCY_DECISION = BusinessDecision(
    requires_follow_up=True,
    follow_up_reason=messages.EMERGENCY_REASON,
    suggested_action=messages.EMERGENCY_SUGGESTED,
)

_STATIC_DECISIONS: dict[CallPurpose, BusinessDecision] = {
    CallPurpose.CALLBACK_REQUEST: BusinessDecision(
        True, messages.CALLBACK_REASON, messages.CALLBACK_SUGGESTED,
    ),
    CallPurpose.STAFF_MESSAGE: BusinessDecision(
        True, messages.STAFF_MESSAGE_REASON, messages.STAFF_MESSAGE_SUGGESTED,
    ),
    CallPurpose.BILLING: BusinessDecision(
        True, messages.BILLING_REASON, messages.BILLING_SUGGESTED,
    ),
}

_NO_FOLLOW_UP = BusinessDecision(
    requires_follow_up=False,
    follow_up_reason=None,
    suggested_action=messages.NO_FOLLOW_UP_SUGGESTED,
)


def get_business_decision(
    call_purpose: str | None,
    preferred_appointment: str | None,
    existing_appointment: str | None,
    started_at: str | None,
    unanswered_question: str | None = None,
) -> BusinessDecision:
    call_time = parse_datetime(started_at)

    def within_urgent_window(value: str | None) -> bool:
        # Patient times are clinic-local; the call time is UTC.
        appointment_time = parse_clinic_datetime(value, reference=call_time)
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
        else:  # cancellation; rebooking preference can also be time-sensitive
            urgent = existing_soon or preferred_soon

        if urgent:
            action = messages.URGENT_APPOINTMENT_SUGGESTED.format(
                hours=URGENT_APPOINTMENT_WINDOW_HOURS
            )
        elif call_purpose == CallPurpose.CANCELLATION:
            action = (
                messages.PROCESS_CANCELLATION_REBOOK_SUGGESTED
                if (preferred_appointment or "").strip()
                else messages.PROCESS_CANCELLATION_SUGGESTED
            )
        else:
            action = messages.COORDINATE_APPOINTMENT_SUGGESTED

        return BusinessDecision(
            requires_follow_up=True,
            follow_up_reason=messages.APPOINTMENT_REASON[CallPurpose(call_purpose)],
            suggested_action=action,
        )

    if call_purpose == CallPurpose.GENERAL_INQUIRY and (unanswered_question or "").strip():
        return BusinessDecision(
            True,
            messages.UNANSWERED_QUESTION_REASON,
            messages.UNANSWERED_QUESTION_SUGGESTED,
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
    rescheduling uses the earlier of the existing appointment and the
    requested new appointment, so staff act before whichever deadline comes
    first; cancellation uses the earlier of the existing appointment and any
    rebooking preference; callback
    requests use the callback time; emergencies are due at the time of the
    call; a staff message about today's appointment is due at that
    appointment. Anything else has no due date.
    """
    call_start = parse_datetime(started_at)
    if call_purpose == CallPurpose.APPOINTMENT_REQUEST:
        return parse_clinic_datetime(preferred_appointment, reference=call_start)
    if call_purpose == CallPurpose.RESCHEDULING:
        dates = [
            parsed
            for parsed in (
                parse_clinic_datetime(existing_appointment, reference=call_start),
                parse_clinic_datetime(preferred_appointment, reference=call_start),
            )
            if parsed is not None
        ]
        return min(dates) if dates else None
    if call_purpose == CallPurpose.CANCELLATION:
        dates = [
            parsed
            for parsed in (
                parse_clinic_datetime(existing_appointment, reference=call_start),
                parse_clinic_datetime(preferred_appointment, reference=call_start),
            )
            if parsed is not None
        ]
        return min(dates) if dates else None
    if call_purpose == CallPurpose.CALLBACK_REQUEST:
        return parse_clinic_datetime(preferred_callback_time, reference=call_start)
    if call_purpose == CallPurpose.EMERGENCY:
        return parse_datetime(started_at)
    if is_time_sensitive_staff_message(call_purpose, existing_appointment, started_at):
        return parse_clinic_datetime(existing_appointment, reference=call_start)
    return None

