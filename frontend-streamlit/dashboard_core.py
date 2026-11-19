"""Pure dashboard logic (filtering, sorting, KPIs, formatting). No Streamlit or I/O."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from typing import Any
from zoneinfo import ZoneInfo

TIME_ZONE = ZoneInfo("America/Toronto")
PAGE_SIZE = 10
DATETIME_FORMAT = "%d-%m-%Y %H:%M"

PRIORITY_RANK = {"urgent": 0, "high": 1, "normal": 2, "low": 3}
VALID_TASK_STATUSES = ("To-Do", "In Progress", "Complete")

TASK_TYPE_LABELS = {
    "appointment_request": "Appointment",
    "rescheduling": "Reschedule",
    "cancellation": "Cancel",
    "emergency": "Emergency",
    "billing": "Billing",
    "staff_message": "Staff message",
    "callback_request": "Callback",
    "general_inquiry": "General inquiry",
    "other": "Other",
}

Row = dict[str, Any]


# ---------------------------------------------------------------- dates ----

def get_date_range(
    period: str,
    custom_start: date | None = None,
    custom_end: date | None = None,
    now: datetime | None = None,
) -> tuple[datetime, datetime] | None:
    """Return (start, end) or None when a custom range is incomplete."""
    now = now or datetime.now(TIME_ZONE)

    if period == "week":
        return now - timedelta(days=7), now
    if period == "month":
        return now.replace(day=1, hour=0, minute=0, second=0, microsecond=0), now
    if period == "custom":
        if not custom_start or not custom_end:
            return None
        return (
            datetime.combine(custom_start, time.min, tzinfo=TIME_ZONE),
            datetime.combine(custom_end, time.max, tzinfo=TIME_ZONE),
        )
    return now - timedelta(hours=24), now


def parse_ts(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=ZoneInfo("UTC"))


def format_datetime(value: str | None) -> str:
    parsed = parse_ts(value)
    return parsed.astimezone(TIME_ZONE).strftime(DATETIME_FORMAT) if parsed else "Not available"


def format_duration(seconds: int | None) -> str:
    if seconds is None:
        return "—"
    safe = max(0, int(seconds))
    return f"{safe // 60}m {safe % 60}s"


# --------------------------------------------------- normalisation / rules --

def normalize(value: str | None) -> str:
    return (value or "").lower().strip()


def display_value(value: Any) -> str:
    return str(value) if value not in (None, "") and str(value).strip() else "Not provided"


def is_consent_granted(call: Row) -> bool:
    return normalize(call.get("consent_status")) == "granted"


def is_active_task(status: str | None) -> bool:
    return normalize(status) in ("new", "to-do", "todo", "in progress")


def is_to_do_task(status: str | None) -> bool:
    return normalize(status) in ("new", "to-do", "todo")


def is_in_progress_task(status: str | None) -> bool:
    return normalize(status) == "in progress"


def call_display_name(call: Row | None) -> str:
    """Caller-provided patient name only; never a system-supplied name."""
    return ((call or {}).get("patient_name") or "").strip() or "Not provided"


def call_display_phone(call: Row) -> str:
    return (
        (call.get("patient_phone") or "").strip()
        or (call.get("caller_phone") or "").strip()
        or "Not available"
    )


def priority_rank(priority: str | None) -> int:
    return PRIORITY_RANK.get(normalize(priority), 2)


def format_purpose(value: str | None) -> str:
    return value.replace("_", " ").title() if value else "Not specified"


def task_type(call: Row | None) -> str:
    if not call:
        return "Other"
    purpose = normalize(call.get("call_purpose"))
    return TASK_TYPE_LABELS.get(purpose) or format_purpose(purpose)


def call_summary(call: Row | None, task: Row | None) -> str:
    return (
        (call or {}).get("summary")
        or (task or {}).get("description")
        or (task or {}).get("title")
        or "No summary available"
    )


def follow_up_action(task: Row | None) -> str:
    return (task or {}).get("description") or "No follow-up action specified"


def new_task_fields(new_status: str, now: datetime | None = None) -> tuple[dict, str]:
    """Return (task update, call follow_up_status) for a status change."""
    if new_status not in VALID_TASK_STATUSES:
        raise ValueError("Invalid task status.")
    stamp = (now or datetime.now(TIME_ZONE)).isoformat()
    complete = normalize(new_status) == "complete"
    task_update = {
        "status": new_status,
        "completed_at": stamp if complete else None,
        "updated_at": stamp,
    }
    return task_update, ("Resolved" if complete else new_status)


# --------------------------------------------------------- follow-up rows --

@dataclass
class Filters:
    name: str = ""
    phone: str = ""
    purpose: str = "all"
    summary: str = ""
    action: str = ""
    priority: str = "all"
    status: str = "active"

    def signature(self) -> tuple:
        return (self.name, self.phone, self.purpose, self.summary,
                self.action, self.priority, self.status)


def _contains(haystack: str, needle: str) -> bool:
    return needle.lower().strip() in haystack.lower()


def _status_matches(selected: str, status: str) -> bool:
    if selected == "all":
        return True
    if selected == "active":
        return is_active_task(status) or status == "task missing"
    if selected == "to-do":
        return status in ("to-do", "todo", "new")
    if selected == "in progress":
        return status == "in progress"
    if selected == "complete":
        return status in ("complete", "completed")
    if selected == "task missing":
        return status == "task missing"
    return False


def build_follow_up_rows(calls: list[Row], tasks: list[Row], filters: Filters) -> list[dict]:
    """Rows of {task, call, missing}, filtered and sorted (priority, then newest)."""
    call_by_id = {c["id"]: c for c in calls}
    granted = [c for c in calls if is_consent_granted(c)]
    calls_with_tasks = {t["call_id"] for t in tasks if t.get("call_id") is not None}

    rows = [
        {"task": t, "call": call_by_id[t["call_id"]], "missing": False}
        for t in tasks
        if t.get("call_id") is not None and t["call_id"] in call_by_id
    ]
    rows += [
        {"task": None, "call": c, "missing": True}
        for c in granted
        if c.get("requires_follow_up") is True and c["id"] not in calls_with_tasks
    ]

    def keep(row: dict) -> bool:
        task, call = row["task"], row["call"]
        phone = call_display_phone(call) if call else ((task or {}).get("caller_phone") or "")
        priority = normalize((task or {}).get("priority") or (call or {}).get("priority") or "Normal")
        status = normalize((task or {}).get("status") or "Task missing")
        return (
            _contains(call_display_name(call), filters.name)
            and _contains(phone, filters.phone)
            and (filters.purpose == "all" or normalize((call or {}).get("call_purpose")) == filters.purpose)
            and _contains(call_summary(call, task), filters.summary)
            and _contains(follow_up_action(task), filters.action)
            and (filters.priority == "all" or priority == filters.priority)
            and _status_matches(filters.status, status)
        )

    def sort_key(row: dict) -> tuple:
        task, call = row["task"], row["call"]
        created = parse_ts((task or {}).get("created_at") or (call or {}).get("created_at"))
        return (
            priority_rank((task or {}).get("priority") or (call or {}).get("priority")),
            -(created.timestamp() if created else 0),
        )

    return sorted((r for r in rows if keep(r)), key=sort_key)


# --------------------------------------------------------------- metrics ---

def compute_metrics(calls: list[Row], tasks: list[Row]) -> dict[str, Any]:
    active = [t for t in tasks if is_active_task(t.get("status"))]
    active_call_ids = {t["call_id"] for t in active if t.get("call_id") is not None}
    granted = [c for c in calls if is_consent_granted(c)]
    total_seconds = sum(c.get("call_duration_seconds") or 0 for c in calls)
    return {
        "total_calls": len(calls),
        "appointment_requests": sum(
            1 for c in granted
            if normalize(c.get("call_purpose")) == "appointment_request" and c["id"] in active_call_ids
        ),
        "active_tasks": len(active),
        "to_do": sum(1 for t in active if is_to_do_task(t.get("status"))),
        "in_progress": sum(1 for t in active if is_in_progress_task(t.get("status"))),
        "call_minutes": round(total_seconds / 60, 1),
    }


def paginate(items: list, page: int, size: int = PAGE_SIZE) -> tuple[list, int, int]:
    """Return (page items, clamped page, total pages)."""
    total_pages = max(1, -(-len(items) // size))
    page = min(max(1, page), total_pages)
    return items[(page - 1) * size : page * size], page, total_pages
