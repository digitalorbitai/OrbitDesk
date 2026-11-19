"""Persistence for calls and follow-up tasks (Supabase / PostgREST)."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from app.schemas.records import CallRecord, FollowUpTaskDetails, FollowUpTaskRecord

logger = logging.getLogger(__name__)


class Table(StrEnum):
    CALLS = "calls"
    FOLLOW_UP_TASKS = "follow_up_tasks"


class Column(StrEnum):
    ID = "id"
    VAPI_CALL_ID = "vapi_call_id"
    CALL_ID = "call_id"
    FOLLOW_UP_STATUS = "follow_up_status"


class PersistenceOperation(StrEnum):
    CALL_LOOKUP = "call_lookup"
    CALL_SAVE = "call_save"
    TASK_CLEANUP = "task_cleanup"
    TASK_INSERT = "task_insert"
    TASK_UPDATE = "task_update"


class PersistenceError(Exception):
    """A database operation failed. `call_id` is set when the call row was
    already saved, so the caller can report it."""

    def __init__(self, operation: PersistenceOperation, call_id: int | None = None) -> None:
        super().__init__(operation.value)
        self.operation = operation
        self.call_id = call_id


@dataclass(frozen=True)
class SavedCall:
    id: int
    vapi_call_id: str


def _first_row(response: Any) -> dict | None:
    data = getattr(response, "data", None)
    if isinstance(data, list):
        return data[0] if data else None
    return data or None


class CallRepository:
    def __init__(self, client: Any) -> None:
        self._client = client

    def get_follow_up_status(self, vapi_call_id: str) -> str | None:
        """Current follow-up status of a stored call, or None if not stored."""
        try:
            row = _first_row(
                self._client.table(Table.CALLS)
                .select(Column.FOLLOW_UP_STATUS)
                .eq(Column.VAPI_CALL_ID, vapi_call_id)
                .limit(1)
                .execute()
            )
        except Exception as exc:  # noqa: BLE001
            raise PersistenceError(PersistenceOperation.CALL_LOOKUP) from exc
        return (row or {}).get(Column.FOLLOW_UP_STATUS)

    def upsert_call(self, record: CallRecord) -> SavedCall:
        try:
            row = _first_row(
                self._client.table(Table.CALLS)
                .upsert(record.model_dump(mode="json"), on_conflict=Column.VAPI_CALL_ID)
                .execute()
            )
        except Exception as exc:  # noqa: BLE001
            raise PersistenceError(PersistenceOperation.CALL_SAVE) from exc
        if not row:
            raise PersistenceError(PersistenceOperation.CALL_SAVE)
        return SavedCall(id=row[Column.ID], vapi_call_id=row.get(Column.VAPI_CALL_ID, record.vapi_call_id))

    def delete_follow_up_tasks(self, call_id: int) -> None:
        try:
            self._client.table(Table.FOLLOW_UP_TASKS).delete().eq(Column.CALL_ID, call_id).execute()
        except Exception as exc:  # noqa: BLE001
            raise PersistenceError(PersistenceOperation.TASK_CLEANUP, call_id) from exc

    def insert_follow_up_task_if_absent(self, record: FollowUpTaskRecord) -> None:
        """Create the task unless one exists (unique constraint on call_id)."""
        try:
            self._client.table(Table.FOLLOW_UP_TASKS).upsert(
                record.model_dump(mode="json"),
                on_conflict=Column.CALL_ID,
                ignore_duplicates=True,
            ).execute()
        except Exception as exc:  # noqa: BLE001
            raise PersistenceError(PersistenceOperation.TASK_INSERT, record.call_id) from exc

    def update_follow_up_task_details(self, call_id: int, details: FollowUpTaskDetails) -> None:
        try:
            self._client.table(Table.FOLLOW_UP_TASKS).update(
                details.model_dump(mode="json")
            ).eq(Column.CALL_ID, call_id).execute()
        except Exception as exc:  # noqa: BLE001
            raise PersistenceError(PersistenceOperation.TASK_UPDATE, call_id) from exc
