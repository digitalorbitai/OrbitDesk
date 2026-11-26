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
    calls = [{"id": 1, "consent_status": ConsentStatus.GRANTED}]
    tasks = [
        _task(10, 1, due_hours=20),    # within 48h -> High (stored Normal is ignored)
        _task(11, 1, due_hours=72),    # beyond -> Normal
        _task(12, 1, due_hours=None),  # no due date -> Low
        _task(13, 1, due_hours=-5),    # overdue -> High
    ]
    out = dashboard_service.list_follow_up_tasks(
        FakeRepo(calls, tasks), DashboardPeriod.LAST_24_HOURS, None, None
    )
    assert {t["id"]: t["priority"] for t in out} == {
        10: "High", 11: "Normal", 12: "Low", 13: "High",
    }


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
