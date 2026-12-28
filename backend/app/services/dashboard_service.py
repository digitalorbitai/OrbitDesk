"""Dashboard use cases: reporting-period reads and task status changes."""

from __future__ import annotations

from datetime import date, datetime, timezone
from http import HTTPStatus

from app.core.constants import DEFAULT_PRACTICE_NAME
from app.core.error_messages import ErrorMessage
from app.core.errors import ApiError
from app.domain.call_rules import compute_task_priority, is_time_sensitive_staff_message, is_urgent_procedure, normalize_consent, parse_datetime
from app.domain.enums import CallbackConsentStatus, CallPurpose, ConsentStatus, DashboardPeriod, FollowUpStatus, TaskPriority, TaskStatus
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


def _parse_due_at(value: object) -> datetime | None:
    """A task's due date as an aware datetime, whatever shape the row has."""
    if isinstance(value, datetime):
        return value
    if isinstance(value, str) and value.strip():
        return parse_datetime(value)
    return None


def _with_live_priority(
    task: dict,
    now: datetime,
    is_emergency: bool | None = None,
    is_urgent_procedure: bool | None = None,
    is_time_sensitive: bool | None = None,
) -> dict:
    """Overwrite the stored priority with the live one derived from due_at,
    so the dashboard always shows the priority as of this pull. Urgent is
    purpose- and procedure-based, not time-based: when the call is known,
    emergency or an urgent procedure wins; otherwise a stored Urgent is
    kept (the status-change path has no call in hand)."""
    if is_emergency is None:
        is_emergency = task.get("priority") == TaskPriority.URGENT
    if is_urgent_procedure is None:
        is_urgent_procedure = task.get("priority") == TaskPriority.URGENT
    if is_time_sensitive is None:
        is_time_sensitive = task.get("priority") == TaskPriority.URGENT
    task["priority"] = compute_task_priority(
        _parse_due_at(task.get("due_at")),
        now,
        is_emergency,
        is_urgent_procedure,
        is_time_sensitive,
    ).value
    return task


def _with_patient_phone(tasks: list[dict], calls: list[dict]) -> list[dict]:
    """Expose the linked call's one stored phone field on task responses."""
    phone_by_call_id = {call["id"]: call.get("patient_phone") for call in calls}
    for task in tasks:
        task["patient_phone"] = phone_by_call_id.get(task.get("call_id"))
    return tasks


def list_follow_up_tasks(
    repository: DashboardRepository,
    period: DashboardPeriod,
    start_date: date | None,
    end_date: date | None,
    now: datetime | None = None,
) -> list[dict]:
    """Tasks for calls in the period. Calls with granted AI consent are
    eligible, as are minimal callback tasks where the caller declined AI
    processing but explicitly consented to a front-desk callback. Priority
    is derived live from each task's due date on every pull; emergency
    calls and urgent procedures are Urgent whatever their due date."""
    calls = list_calls(repository, period, start_date, end_date)
    granted_ids = [
        call["id"]
        for call in calls
        if normalize_consent(call.get("consent_status")) == ConsentStatus.GRANTED
        or (
            isinstance(call.get("structured_analysis"), dict)
            and call["structured_analysis"].get("callbackConsent")
            == CallbackConsentStatus.GRANTED
        )
    ]
    purpose_by_call_id = {call["id"]: call.get("call_purpose") for call in calls}
    time_sensitive_by_call_id = {
        call["id"]: is_time_sensitive_staff_message(
            call.get("call_purpose"),
            call.get("existing_appointment_datetime"),
            call.get("call_started_at"),
        )
        for call in calls
    }
    urgent_procedure_by_call_id = {
        call["id"]: is_urgent_procedure(
            call.get("reason_for_visit"), call.get("service_requested")
        )
        for call in calls
    }
    now = now or datetime.now(timezone.utc)
    tasks = [
        _with_live_priority(
            task,
            now,
            is_emergency=(
                purpose_by_call_id.get(task.get("call_id")) == CallPurpose.EMERGENCY
            ),
            is_urgent_procedure=urgent_procedure_by_call_id.get(
                task.get("call_id"), False
            ),
            is_time_sensitive=time_sensitive_by_call_id.get(
                task.get("call_id"), False
            ),
        )
        for task in repository.list_tasks_for_calls(granted_ids)
    ]
    return _with_patient_phone(tasks, calls)


def get_task_history(repository: DashboardRepository, task_id: int) -> list[dict]:
    """Status changes of a task, newest first."""
    if repository.get_task(task_id) is None:
        raise ApiError(HTTPStatus.NOT_FOUND, ErrorMessage.TASK_NOT_FOUND)
    return repository.list_task_history(task_id)


def list_task_history_in_period(
    repository: DashboardRepository,
    period: DashboardPeriod,
    start_date: date | None,
    end_date: date | None,
) -> list[dict]:
    """Status changes in the reporting period, newest first, across all tasks.

    The admin view aggregates these by staff member; the rows carry the
    actor id and the name as it was when the change was made, so grouping
    by id (not by the name string) stays correct when one person appears
    under two names.
    """
    start, end = _range(period, start_date, end_date)
    return repository.list_task_history_in_range(start, end)


def list_overdue_tasks(repository: DashboardRepository) -> list[dict]:
    """Open follow-up tasks past their due time, as of right now.

    Never scoped to a reporting period: the admin view shows the same
    overdue count whatever period is selected.
    """
    tasks = repository.list_overdue_tasks(datetime.now(timezone.utc))
    calls = repository.list_calls_by_ids([task.get("call_id") for task in tasks])
    return _with_patient_phone(tasks, calls)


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
    result = updated or {**task, "status": new_status.value}
    calls = repository.list_calls_by_ids([result.get("call_id")])
    return _with_live_priority(_with_patient_phone([result], calls)[0], stamp)

