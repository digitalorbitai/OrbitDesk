"""Shared persistence vocabulary: tables, columns and typed failures."""

from __future__ import annotations

from enum import StrEnum
from typing import Any

from app.core.error_messages import ErrorMessage


class Table(StrEnum):
    CALLS = "calls"
    FOLLOW_UP_TASKS = "follow_up_tasks"
    TASK_STATUS_HISTORY = "task_status_history"
    PROFILES = "profiles"
    OFFICE_SETTINGS = "office_settings"
    SECURITY_AUDIT_LOGS = "security_audit_logs"


class Column(StrEnum):
    ID = "id"
    VAPI_CALL_ID = "vapi_call_id"
    CALL_ID = "call_id"
    PATIENT_PHONE = "patient_phone"
    TASK_ID = "task_id"
    CHANGED_AT = "changed_at"
    FOLLOW_UP_STATUS = "follow_up_status"
    CREATED_AT = "created_at"
    FULL_NAME = "full_name"
    ROLE = "role"
    PRACTICE_NAME = "practice_name"
    DUE_AT = "due_at"
    STATUS = "status"
    LAST_LOGIN_AT = "last_login_at"
    EMAIL = "email"
    IS_ACTIVE = "is_active"
    MUST_CHANGE_PASSWORD = "must_change_password"
    IS_INTERNAL_SUPER_ADMIN = "is_internal_super_admin"
    ACTOR_ID = "actor_id"
    ACTOR_EMAIL = "actor_email"
    EVENT_TYPE = "event_type"
    TARGET_USER_ID = "target_user_id"
    METADATA = "metadata"


class PersistenceOperation(StrEnum):
    CALL_LOOKUP = "call_lookup"
    CALL_SAVE = "call_save"
    TASK_CLEANUP = "task_cleanup"
    TASK_INSERT = "task_insert"
    TASK_UPDATE = "task_update"
    PROFILE_LOOKUP = "profile_lookup"
    SETTINGS_LOOKUP = "settings_lookup"
    CALLS_QUERY = "calls_query"
    TASKS_QUERY = "tasks_query"
    TASK_STATUS_UPDATE = "task_status_update"
    TASK_HISTORY_QUERY = "task_history_query"
    OVERDUE_TASKS_QUERY = "overdue_tasks_query"
    CALLS_COUNT_QUERY = "calls_count_query"
    PROFILE_UPDATE = "profile_update"
    USER_LOOKUP = "user_lookup"
    USER_CREATE = "user_create"
    USER_UPDATE = "user_update"
    AUDIT_LOG = "audit_log"


_CLIENT_MESSAGES: dict[PersistenceOperation, ErrorMessage] = {
    PersistenceOperation.CALL_LOOKUP: ErrorMessage.CALL_LOOKUP_FAILED,
    PersistenceOperation.CALL_SAVE: ErrorMessage.CALL_SAVE_FAILED,
    PersistenceOperation.TASK_CLEANUP: ErrorMessage.TASK_CLEANUP_FAILED,
    PersistenceOperation.TASK_INSERT: ErrorMessage.TASK_INSERT_FAILED,
    PersistenceOperation.TASK_UPDATE: ErrorMessage.TASK_UPDATE_FAILED,
    PersistenceOperation.PROFILE_LOOKUP: ErrorMessage.PROFILE_LOOKUP_FAILED,
    PersistenceOperation.SETTINGS_LOOKUP: ErrorMessage.SETTINGS_LOOKUP_FAILED,
    PersistenceOperation.CALLS_QUERY: ErrorMessage.CALLS_QUERY_FAILED,
    PersistenceOperation.TASKS_QUERY: ErrorMessage.TASKS_QUERY_FAILED,
    PersistenceOperation.TASK_STATUS_UPDATE: ErrorMessage.TASK_STATUS_UPDATE_FAILED,
    PersistenceOperation.TASK_HISTORY_QUERY: ErrorMessage.TASK_HISTORY_QUERY_FAILED,
    PersistenceOperation.OVERDUE_TASKS_QUERY: ErrorMessage.OVERDUE_TASKS_QUERY_FAILED,
    PersistenceOperation.CALLS_COUNT_QUERY: ErrorMessage.CALLS_COUNT_QUERY_FAILED,
    PersistenceOperation.PROFILE_UPDATE: ErrorMessage.PROFILE_UPDATE_FAILED,
    PersistenceOperation.USER_LOOKUP: ErrorMessage.USER_MANAGEMENT_FAILED,
    PersistenceOperation.USER_CREATE: ErrorMessage.USER_MANAGEMENT_FAILED,
    PersistenceOperation.USER_UPDATE: ErrorMessage.USER_MANAGEMENT_FAILED,
    PersistenceOperation.AUDIT_LOG: ErrorMessage.AUDIT_LOG_FAILED,
}


class PersistenceError(Exception):
    """A database operation failed. `call_id` is set when the call row was
    already saved, so the caller can report it."""

    def __init__(self, operation: PersistenceOperation, call_id: int | None = None) -> None:
        super().__init__(operation.value)
        self.operation = operation
        self.call_id = call_id

    @property
    def client_message(self) -> ErrorMessage:
        return _CLIENT_MESSAGES[self.operation]


def first_row(response: Any) -> dict | None:
    data = getattr(response, "data", None)
    if isinstance(data, list):
        return data[0] if data else None
    return data or None


def all_rows(response: Any) -> list[dict]:
    data = getattr(response, "data", None)
    return list(data) if isinstance(data, list) else []
