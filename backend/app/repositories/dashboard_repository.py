"""Read/update access for the dashboard, acting as the signed-in staff member."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from app.core.constants import DASHBOARD_CALL_LIMIT, SELECT_ALL_COLUMNS
from app.repositories.common import (
    Column,
    PersistenceError,
    PersistenceOperation,
    Table,
    all_rows,
    first_row,
)
from app.schemas.records import CallFollowUpStatusUpdate, TaskStatusUpdate


class DashboardRepository:
    def __init__(self, client: Any) -> None:
        self._client = client

    def get_staff_profile(self, user_id: str) -> dict | None:
        try:
            return first_row(
                self._client.table(Table.PROFILES)
                .select(f"{Column.FULL_NAME}, {Column.EMAIL}, {Column.ROLE}, {Column.IS_ACTIVE}, {Column.MUST_CHANGE_PASSWORD}, {Column.IS_INTERNAL_SUPER_ADMIN}")
                .eq(Column.ID, user_id)
                .limit(1)
                .execute()
            )
        except Exception as exc:  # noqa: BLE001
            raise PersistenceError(PersistenceOperation.PROFILE_LOOKUP) from exc

    def get_last_login_at(self, user_id: str) -> str | None:
        """Previous sign-in time of a staff member (ISO string), or None."""
        try:
            row = first_row(
                self._client.table(Table.PROFILES)
                .select(Column.LAST_LOGIN_AT)
                .eq(Column.ID, user_id)
                .limit(1)
                .execute()
            )
        except Exception as exc:  # noqa: BLE001
            raise PersistenceError(PersistenceOperation.PROFILE_LOOKUP) from exc
        return (row or {}).get(Column.LAST_LOGIN_AT)

    def count_calls_since(self, since: datetime) -> int:
        """Calls that landed after `since` (by created_at, not call start)."""
        try:
            response = (
                self._client.table(Table.CALLS)
                .select(Column.ID, count="exact")
                .gt(Column.CREATED_AT, since.isoformat())
                .execute()
            )
        except Exception as exc:  # noqa: BLE001
            raise PersistenceError(PersistenceOperation.CALLS_COUNT_QUERY) from exc
        count = getattr(response, "count", None)
        return count if count is not None else len(response.data or [])

    def update_last_login_at(self, user_id: str, at: datetime) -> None:
        """Stamp a staff member's last sign-in time.

        Call this on a repository built with the service-role client: there
        is no UPDATE policy on profiles, so a signed-in user cannot update
        their own row.
        """
        try:
            self._client.table(Table.PROFILES).update(
                {Column.LAST_LOGIN_AT: at.isoformat()}
            ).eq(Column.ID, user_id).execute()
        except Exception as exc:  # noqa: BLE001
            raise PersistenceError(PersistenceOperation.PROFILE_UPDATE) from exc

    def get_practice_name(self) -> str | None:
        try:
            row = first_row(
                self._client.table(Table.OFFICE_SETTINGS)
                .select(Column.PRACTICE_NAME)
                .limit(1)
                .execute()
            )
        except Exception as exc:  # noqa: BLE001
            raise PersistenceError(PersistenceOperation.SETTINGS_LOOKUP) from exc
        return (row or {}).get(Column.PRACTICE_NAME)

    def list_calls(self, start: datetime, end: datetime) -> list[dict]:
        # created_at, because older rows can have call_started_at empty.
        try:
            return all_rows(
                self._client.table(Table.CALLS)
                .select(SELECT_ALL_COLUMNS)
                .gte(Column.CREATED_AT, start.isoformat())
                .lte(Column.CREATED_AT, end.isoformat())
                .order(Column.CREATED_AT, desc=True)
                .limit(DASHBOARD_CALL_LIMIT)
                .execute()
            )
        except Exception as exc:  # noqa: BLE001
            raise PersistenceError(PersistenceOperation.CALLS_QUERY) from exc

    def list_calls_by_ids(self, call_ids: list[int]) -> list[dict]:
        """Linked calls for task responses (patient_phone lives only there)."""
        unique_ids = sorted({call_id for call_id in call_ids if call_id is not None})
        if not unique_ids:
            return []
        try:
            return all_rows(
                self._client.table(Table.CALLS)
                .select(f"{Column.ID}, {Column.PATIENT_PHONE}")
                .in_(Column.ID, unique_ids)
                .execute()
            )
        except Exception as exc:  # noqa: BLE001
            raise PersistenceError(PersistenceOperation.CALLS_QUERY) from exc

    def list_tasks_for_calls(self, call_ids: list[int]) -> list[dict]:
        if not call_ids:
            return []
        try:
            return all_rows(
                self._client.table(Table.FOLLOW_UP_TASKS)
                .select(SELECT_ALL_COLUMNS)
                .in_(Column.CALL_ID, call_ids)
                .order(Column.CREATED_AT, desc=True)
                .execute()
            )
        except Exception as exc:  # noqa: BLE001
            raise PersistenceError(PersistenceOperation.TASKS_QUERY) from exc

    def get_task(self, task_id: int) -> dict | None:
        try:
            return first_row(
                self._client.table(Table.FOLLOW_UP_TASKS)
                .select(SELECT_ALL_COLUMNS)
                .eq(Column.ID, task_id)
                .limit(1)
                .execute()
            )
        except Exception as exc:  # noqa: BLE001
            raise PersistenceError(PersistenceOperation.TASKS_QUERY) from exc

    def list_task_history(self, task_id: int) -> list[dict]:
        try:
            return all_rows(
                self._client.table(Table.TASK_STATUS_HISTORY)
                .select(SELECT_ALL_COLUMNS)
                .eq(Column.TASK_ID, task_id)
                .order(Column.CHANGED_AT, desc=True)
                .execute()
            )
        except Exception as exc:  # noqa: BLE001
            raise PersistenceError(PersistenceOperation.TASK_HISTORY_QUERY) from exc

    def list_task_history_in_range(self, start: datetime, end: datetime) -> list[dict]:
        """Status changes in a time range, newest first, across all tasks."""
        try:
            return all_rows(
                self._client.table(Table.TASK_STATUS_HISTORY)
                .select(SELECT_ALL_COLUMNS)
                .gte(Column.CHANGED_AT, start.isoformat())
                .lte(Column.CHANGED_AT, end.isoformat())
                .order(Column.CHANGED_AT, desc=True)
                .execute()
            )
        except Exception as exc:  # noqa: BLE001
            raise PersistenceError(PersistenceOperation.TASK_HISTORY_QUERY) from exc

    def list_overdue_tasks(self, now: datetime) -> list[dict]:
        """Open tasks whose due date has passed, as of `now`.

        Never scoped to a reporting period: the admin view shows these
        whatever period is selected, so switching periods cannot hide them.
        Stored priorities are returned as-is; the admin view shows counts
        only, and live priority derivation lives in the period task list.
        """
        try:
            return all_rows(
                self._client.table(Table.FOLLOW_UP_TASKS)
                .select(SELECT_ALL_COLUMNS)
                .lt(Column.DUE_AT, now.isoformat())
                .in_(Column.STATUS, ["To-Do", "In Progress"])
                .order(Column.DUE_AT)
                .execute()
            )
        except Exception as exc:  # noqa: BLE001
            raise PersistenceError(PersistenceOperation.OVERDUE_TASKS_QUERY) from exc

    def update_task_status(self, task_id: int, update: TaskStatusUpdate) -> dict | None:
        try:
            return first_row(
                self._client.table(Table.FOLLOW_UP_TASKS)
                .update(update.model_dump(mode="json"))
                .eq(Column.ID, task_id)
                .execute()
            )
        except Exception as exc:  # noqa: BLE001
            raise PersistenceError(PersistenceOperation.TASK_STATUS_UPDATE) from exc

    def update_call_follow_up_status(self, call_id: int, update: CallFollowUpStatusUpdate) -> None:
        try:
            self._client.table(Table.CALLS).update(update.model_dump(mode="json")).eq(
                Column.ID, call_id
            ).execute()
        except Exception as exc:  # noqa: BLE001
            raise PersistenceError(PersistenceOperation.TASK_STATUS_UPDATE, call_id) from exc
