"""Dashboard task priority is derived live from due_at on every pull."""

from datetime import datetime, timedelta, timezone

from app.domain.enums import ConsentStatus, DashboardPeriod
from app.services import dashboard_service


class FakeRepo:
    def __init__(self, calls, tasks):
        self.calls = calls
        self.tasks = tasks

    def list_calls(self, start, end):
        return self.calls

    def list_tasks_for_calls(self, call_ids):
        return [t for t in self.tasks if t.get("call_id") in call_ids]


NOW = datetime.now(timezone.utc)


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
        FakeRepo(calls, tasks), DashboardPeriod.LAST_24_HOURS, None, None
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
        FakeRepo(calls, tasks), DashboardPeriod.LAST_24_HOURS, None, None
    )
    assert {t["id"]: t["priority"] for t in out} == {10: "Urgent", 11: "Low"}


def test_live_priority_overrides_stored_value():
    calls = [{"id": 1, "consent_status": ConsentStatus.GRANTED}]
    tasks = [_task(10, 1, due_hours=10, stored="Low")]
    out = dashboard_service.list_follow_up_tasks(
        FakeRepo(calls, tasks), DashboardPeriod.LAST_24_HOURS, None, None
    )
    assert out[0]["priority"] == "High"


def test_tasks_still_limited_to_granted_calls():
    calls = [
        {"id": 1, "consent_status": ConsentStatus.GRANTED},
        {"id": 2, "consent_status": ConsentStatus.DECLINED},
    ]
    tasks = [_task(10, 1, due_hours=10), _task(11, 2, due_hours=10)]
    out = dashboard_service.list_follow_up_tasks(
        FakeRepo(calls, tasks), DashboardPeriod.LAST_24_HOURS, None, None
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
        FakeRepo(calls, tasks), DashboardPeriod.LAST_24_HOURS, None, None
    )
    assert {t["id"]: t["priority"] for t in out} == {10: "Urgent", 11: "Low"}
