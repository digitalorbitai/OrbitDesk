"""Dashboard use cases: reporting-period reads and task status changes."""

from __future__ import annotations

from datetime import date, datetime
from http import HTTPStatus

from app.core.constants import DEFAULT_PRACTICE_NAME
from app.core.error_messages import ErrorMessage
from app.core.errors import ApiError
from app.domain.call_rules import normalize_consent
from app.domain.enums import ConsentStatus, DashboardPeriod, FollowUpStatus, TaskStatus
from app.domain.reporting_period import InvalidReportingPeriodError, TIME_ZONE, resolve_period
from app.repositories.dashboard_repository import DashboardRepository
from app.schemas.records import CallFollowUpStatusUpdate, TaskStatusUpdate


def _range(period: DashboardPeriod, start_date: date | None, end_date: date | None):
    try:
        return resolve_period(period, start_date, end_date)
    except InvalidReportingPeriodError as exc:
        raise ApiError(HTTPStatus.BAD_REQUEST, exc.message) from exc


def get_practice_name(repository: DashboardRepository) -> str:
    return repository.get_practice_name() or DEFAULT_PRACTICE_NAME


def list_calls(
    repository: DashboardRepository,
    period: DashboardPeriod,
    start_date: date | None,
    end_date: date | None,
) -> list[dict]:
    start, end = _range(period, start_date, end_date)
    return repository.list_calls(start, end)


def list_follow_up_tasks(
    repository: DashboardRepository,
    period: DashboardPeriod,
    start_date: date | None,
    end_date: date | None,
) -> list[dict]:
    """Tasks for calls in the period. Only calls with granted AI consent are
    eligible for detailed information and follow-up display."""
    calls = list_calls(repository, period, start_date, end_date)
    granted_ids = [
        call["id"]
        for call in calls
        if normalize_consent(call.get("consent_status")) == ConsentStatus.GRANTED
    ]
    return repository.list_tasks_for_calls(granted_ids)


def get_task_history(repository: DashboardRepository, task_id: int) -> list[dict]:
    """Status changes of a task, newest first."""
    if repository.get_task(task_id) is None:
        raise ApiError(HTTPStatus.NOT_FOUND, ErrorMessage.TASK_NOT_FOUND)
    return repository.list_task_history(task_id)


def update_task_status(
    repository: DashboardRepository, task_id: int, new_status: TaskStatus, now: datetime | None = None
) -> dict:
    """Change a task's status and mirror it on the parent call.

    Complete stamps `completed_at` and marks the call Resolved; other statuses
    clear `completed_at` and copy the status onto the call. Who made the change
    is recorded by the database itself (see the task_audit_trail migration).
    """
    task = repository.get_task(task_id)
    if task is None:
        raise ApiError(HTTPStatus.NOT_FOUND, ErrorMessage.TASK_NOT_FOUND)

    stamp = now or datetime.now(TIME_ZONE)
    complete = new_status == TaskStatus.COMPLETE
    updated = repository.update_task_status(
        task_id,
        TaskStatusUpdate(
            status=new_status, completed_at=stamp if complete else None, updated_at=stamp
        ),
    )

    if task.get("call_id") is not None:
        repository.update_call_follow_up_status(
            task["call_id"],
            CallFollowUpStatusUpdate(
                follow_up_status=FollowUpStatus.RESOLVED if complete else FollowUpStatus(new_status.value),
                updated_at=stamp,
            ),
        )
    return updated or {**task, "status": new_status.value}
