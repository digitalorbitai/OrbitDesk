"""Dashboard task priority is derived live from due_at on every pull."""

from datetime import datetime, timedelta, timezone

from app.domain.enums import ConsentStatus, DashboardPeriod, TaskStatus
from app.services import dashboard_service


class FakeRepo:
    def __init__(self, calls, tasks, history=None, overdue=None):
        self.calls = calls
        self.tasks = tasks
        self.history = history if history is not None else []
        self.overdue = overdue if overdue is not None else []

    def list_calls(self, start, end):
        return self.calls

    def list_tasks_for_calls(self, call_ids):
        return [t for t in self.tasks if t.get("call_id") in call_ids]

    def list_calls_by_ids(self, call_ids):
        return [c for c in self.calls if c.get("id") in call_ids]

    def list_task_history_in_range(self, start, end):
        return self.history

    def list_overdue_tasks(self, now):
        return self.overdue

    def get_task(self, task_id):
        return next((t for t in self.tasks if t.get("id") == task_id), None)

    def update_task_status(self, task_id, update):
        task = dict(self.get_task(task_id))
        task["status"] = update.status.value
        return task

    def update_call_follow_up_status(self, call_id, update):
        self.call_status_update = (call_id, update)


# A fixed Wednesday, so no weekend rule is in play and results never depend on the day the
# tests run. The weekend rule has its own test below.
NOW = datetime(2026, 11, 25, 12, 0, tzinfo=timezone.utc)


def _task(task_id, call_id, due_hours=None, stored="Normal"):
    row = {"id": task_id, "call_id": call_id, "priority": stored, "status": "To-Do"}
    if due_hours is not None:
        row["due_at"] = (NOW + timedelta(hours=due_hours)).isoformat()
    return row


def test_live_priority_from_due_date():
    calls = [{"id": 1, "consent_status": ConsentStatus.GRANTED, "call_purpose": "appointment_request"}]
    tasks = [
        _task(10, 1, due_hours=20),    # within 24h -> High (stored Normal is ignored)
        _task(11, 1, due_hours=30),    # 24-48h -> Medium
        _task(12, 1, due_hours=72),    # beyond 48h -> Low
        _task(13, 1, due_hours=None),  # no due date -> Low
        _task(14, 1, due_hours=-5),    # overdue -> High
    ]
    out = dashboard_service.list_follow_up_tasks(
        FakeRepo(calls, tasks), DashboardPeriod.LAST_24_HOURS, None, None, now=NOW
    )
    assert {t["id"]: t["priority"] for t in out} == {
        10: "High", 11: "Medium", 12: "Low", 13: "Low", 14: "High",
    }


def test_emergency_call_is_urgent_whatever_the_due_date():
    calls = [
        {"id": 1, "consent_status": ConsentStatus.GRANTED, "call_purpose": "emergency"},
        {"id": 2, "consent_status": ConsentStatus.GRANTED, "call_purpose": "appointment_request"},
    ]
    tasks = [
        _task(10, 1, due_hours=200),  # far out, still Urgent
        _task(11, 2, due_hours=200),  # same due date, not an emergency -> Low
    ]
    out = dashboard_service.list_follow_up_tasks(
        FakeRepo(calls, tasks), DashboardPeriod.LAST_24_HOURS, None, None, now=NOW
    )
    assert {t["id"]: t["priority"] for t in out} == {10: "Urgent", 11: "Low"}


def test_live_priority_overrides_stored_value():
    calls = [{"id": 1, "consent_status": ConsentStatus.GRANTED}]
    tasks = [_task(10, 1, due_hours=10, stored="Low")]
    out = dashboard_service.list_follow_up_tasks(
        FakeRepo(calls, tasks), DashboardPeriod.LAST_24_HOURS, None, None, now=NOW
    )
    assert out[0]["priority"] == "High"


def test_tasks_still_limited_to_granted_calls():
    calls = [
        {"id": 1, "consent_status": ConsentStatus.GRANTED},
        {"id": 2, "consent_status": ConsentStatus.DECLINED},
    ]
    tasks = [_task(10, 1, due_hours=10), _task(11, 2, due_hours=10)]
    out = dashboard_service.list_follow_up_tasks(
        FakeRepo(calls, tasks), DashboardPeriod.LAST_24_HOURS, None, None, now=NOW
    )
    assert [t["id"] for t in out] == [10]


def test_urgent_procedure_call_is_urgent_whatever_the_due_date():
    calls = [
        {"id": 1, "consent_status": ConsentStatus.GRANTED, "call_purpose": "appointment_request",
         "reason_for_visit": "दांत निकालना (tooth extraction)", "service_requested": "extraction"},
        {"id": 2, "consent_status": ConsentStatus.GRANTED, "call_purpose": "appointment_request",
         "reason_for_visit": "cleaning", "service_requested": "cleaning"},
    ]
    tasks = [
        _task(10, 1, due_hours=200),  # far out, still Urgent
        _task(11, 2, due_hours=200),  # same due date, cleaning -> Low
    ]
    out = dashboard_service.list_follow_up_tasks(
        FakeRepo(calls, tasks), DashboardPeriod.LAST_24_HOURS, None, None, now=NOW
    )
    assert {t["id"]: t["priority"] for t in out} == {10: "Urgent", 11: "Low"}


def test_weekend_rule_shows_in_the_live_priority():
    # Saturday 12:00 Toronto: a task due Sunday evening is 30 hours out (base Medium).
    # The office is closed on Sunday, so Saturday, the last open day, bumps it to High.
    saturday = datetime(2026, 11, 28, 17, 0, tzinfo=timezone.utc)
    task = _task(10, 1)
    task["due_at"] = (saturday + timedelta(hours=30)).isoformat()
    out = dashboard_service.list_follow_up_tasks(
        FakeRepo([{"id": 1, "consent_status": ConsentStatus.GRANTED}], [task]),
        DashboardPeriod.LAST_24_HOURS, None, None, now=saturday,
    )
    assert out[0]["priority"] == "High"


def test_history_in_period_returns_rows_for_the_admin_staff_panel():
    history = [
        {"id": 2, "task_id": 12, "changed_by": "u1", "changed_by_name": "Rakesh Sharma",
         "to_status": "Complete", "changed_at": (NOW - timedelta(hours=5)).isoformat()},
        {"id": 1, "task_id": 12, "changed_by": "u1", "changed_by_name": "Mr. Rakesh Sharma",
         "to_status": "In Progress", "changed_at": (NOW - timedelta(hours=6)).isoformat()},
    ]
    out = dashboard_service.list_task_history_in_period(
        FakeRepo([], [], history=history), DashboardPeriod.LAST_24_HOURS, None, None
    )
    # The service passes the rows through untouched: grouping by staff id
    # (not name) is the frontend's job, so both names for one id survive.
    assert out == history


def test_overdue_list_is_returned_as_of_now():
    overdue = [_task(10, 1, due_hours=-5)]
    calls = [{"id": 1, "patient_phone": "+14165550199"}]
    out = dashboard_service.list_overdue_tasks(FakeRepo(calls, [], overdue=overdue))
    assert out[0]["patient_phone"] == "+14165550199"
    assert "caller_phone" not in out[0]


def test_task_patient_phone_comes_from_linked_call():
    calls = [{
        "id": 1,
        "consent_status": ConsentStatus.GRANTED,
        "patient_phone": "+14165550199",
    }]
    out = dashboard_service.list_follow_up_tasks(
        FakeRepo(calls, [_task(10, 1, due_hours=10)]),
        DashboardPeriod.LAST_24_HOURS,
        None,
        None,
        now=NOW,
    )
    assert out[0]["patient_phone"] == "+14165550199"


def test_declined_call_with_callback_consent_task_is_shown():
    calls = [
        {"id": 1, "consent_status": ConsentStatus.DECLINED,
         "call_purpose": "callback_request",
         "structured_analysis": {"callbackConsent": "granted"}},
        {"id": 2, "consent_status": ConsentStatus.DECLINED,
         "structured_analysis": {"callbackConsent": "declined"}},
    ]
    tasks = [_task(10, 1, due_hours=None), _task(11, 2, due_hours=None)]
    out = dashboard_service.list_follow_up_tasks(
        FakeRepo(calls, tasks), DashboardPeriod.LAST_24_HOURS, None, None, now=NOW
    )
    assert [t["id"] for t in out] == [10]


def test_same_day_staff_message_task_is_urgent_live():
    calls = [{"id": 19, "consent_status": ConsentStatus.GRANTED, "call_purpose": "staff_message",
              "existing_appointment_datetime": "2026-12-24T12:30:00-05:00",
              "call_started_at": "2026-12-24T17:28:18+00:00"}]
    task = {"id": 14, "call_id": 19, "priority": "Low", "status": "To-Do",
            "due_at": "2026-12-24T17:30:00+00:00"}
    out = dashboard_service.list_follow_up_tasks(
        FakeRepo(calls, [task]), DashboardPeriod.LAST_24_HOURS, None, None,
        now=datetime(2026, 12, 24, 17, 29, tzinfo=timezone.utc),
    )
    assert out[0]["priority"] == "Urgent"


def test_update_task_status_response_includes_linked_patient_phone():
    calls = [{"id": 1, "patient_phone": "+14165550199"}]
    tasks = [_task(10, 1, due_hours=10)]
    out = dashboard_service.update_task_status(
        FakeRepo(calls, tasks), 10, TaskStatus.IN_PROGRESS, now=NOW
    )
    assert out["patient_phone"] == "+14165550199"
    assert "caller_phone" not in out
