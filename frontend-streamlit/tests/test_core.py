from datetime import date, datetime

import pytest

import dashboard_core as core

NOW = datetime(2026, 3, 15, 12, 0, tzinfo=core.TIME_ZONE)


def call(id, **kw):
    base = {"id": id, "consent_status": "granted", "created_at": f"2026-03-1{id}T10:00:00+00:00",
            "patient_name": f"participant_00{id}", "call_purpose": "appointment_request",
            "requires_follow_up": True, "priority": "medium", "call_duration_seconds": 60}
    return {**base, **kw}


def task(id, call_id, **kw):
    base = {"id": id, "call_id": call_id, "status": "To-Do", "priority": "Normal",
            "created_at": f"2026-03-1{id}T11:00:00+00:00", "description": "Call them"}
    return {**base, **kw}


def test_date_ranges():
    s, e = core.get_date_range("24h", now=NOW)
    assert (e - s).total_seconds() == 86400
    s, _ = core.get_date_range("month", now=NOW)
    assert (s.day, s.hour) == (1, 0)
    assert core.get_date_range("custom", None, None, now=NOW) is None
    s, e = core.get_date_range("custom", date(2026, 3, 1), date(2026, 3, 2), now=NOW)
    assert s.day == 1 and e.day == 2 and e.hour == 23


def test_formatting():
    assert core.format_datetime("2026-03-01T15:00:00Z") == "01-03-2026 10:00"
    assert core.format_datetime(None) == "Not available"
    assert core.format_duration(125) == "2m 5s"
    assert core.format_duration(None) == "—"
    assert core.format_purpose("staff_message") == "Staff Message"


def test_status_update_fields():
    upd, call_status = core.new_task_fields("Complete", NOW)
    assert upd["completed_at"] and call_status == "Resolved"
    upd, call_status = core.new_task_fields("In Progress", NOW)
    assert upd["completed_at"] is None and call_status == "In Progress"
    with pytest.raises(ValueError):
        core.new_task_fields("Bogus")


def test_rows_default_active_filter_and_missing_task():
    calls = [call(1), call(2), call(3, consent_status="declined")]
    tasks = [task(1, 1), task(2, 2, status="Complete")]
    rows = core.build_follow_up_rows(calls, tasks, core.Filters())
    assert [r["call"]["id"] for r in rows] == [1]

    calls.append(call(4))  # follow-up required, no task
    rows = core.build_follow_up_rows(calls, tasks, core.Filters(status="task missing"))
    assert [r["call"]["id"] for r in rows] == [4] and rows[0]["missing"]


def test_rows_filters_and_sort():
    calls = [call(1), call(2), call(3)]
    tasks = [task(1, 1, priority="Low"), task(2, 2, priority="High"), task(3, 3, priority="Normal")]
    rows = core.build_follow_up_rows(calls, tasks, core.Filters(status="all"))
    assert [r["task"]["priority"] for r in rows] == ["High", "Normal", "Low"]
    assert len(core.build_follow_up_rows(calls, tasks, core.Filters(name="002"))) == 1
    assert len(core.build_follow_up_rows(calls, tasks, core.Filters(priority="low"))) == 1


def test_declined_calls_never_get_missing_task_rows():
    calls = [call(1, consent_status="declined")]
    assert core.build_follow_up_rows(calls, [], core.Filters(status="all")) == []


def test_metrics():
    calls = [call(1), call(2, call_purpose="billing"), call(3, consent_status="declined", call_duration_seconds=30)]
    tasks = [task(1, 1), task(2, 2, status="In Progress")]
    m = core.compute_metrics(calls, tasks)
    assert m == {"total_calls": 3, "appointment_requests": 1, "active_tasks": 2, "to_do": 1,
                 "in_progress": 1, "call_minutes": 2.5}


def test_paginate():
    items = list(range(25))
    assert core.paginate(items, 1) == (items[:10], 1, 3)
    assert core.paginate(items, 99)[1:] == (3, 3)
    assert core.paginate([], 1) == ([], 1, 1)
