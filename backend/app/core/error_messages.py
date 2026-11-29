"""Client-facing error messages returned by the API."""

from __future__ import annotations

from enum import StrEnum


class ErrorMessage(StrEnum):
    UNAUTHORIZED = "Unauthorized"
    INVALID_JSON = "Invalid JSON body"
    INVALID_REPORT = "Invalid report payload"
    MISSING_CALL_ID = "Missing Vapi call ID"
    CONFIGURATION_MISSING = "Supabase configuration missing"
    WEBHOOK_FAILED = "Webhook processing failed"
    CALL_LOOKUP_FAILED = "Could not check existing call"
    CALL_SAVE_FAILED = "Could not save call"
    TASK_CLEANUP_FAILED = "Call saved, but existing task cleanup failed"
    TASK_INSERT_FAILED = "Call saved, but task creation failed"
    TASK_UPDATE_FAILED = "Call saved, but task update failed"
    LOGIN_FAILED = "Login failed. Check your email and password."
    NOT_AUTHENTICATED = "Authentication required"
    SESSION_INVALID = "Your session has expired. Please log in again."
    NO_STAFF_PROFILE = "No authorized staff profile found for this account."
    CUSTOM_PERIOD_REQUIRED = "A custom period requires both start_date and end_date."
    INVALID_DATE_RANGE = "The start date cannot be after the end date."
    TASK_NOT_FOUND = "Follow-up task not found"
    PROFILE_LOOKUP_FAILED = "Could not load the staff profile"
    SETTINGS_LOOKUP_FAILED = "Could not load office settings"
    CALLS_QUERY_FAILED = "Could not load calls"
    TASKS_QUERY_FAILED = "Could not load follow-up tasks"
    TASK_STATUS_UPDATE_FAILED = "Unable to update task"
    TASK_HISTORY_QUERY_FAILED = "Could not load the task history"
    OVERDUE_TASKS_QUERY_FAILED = "Could not load overdue follow-up tasks"
    CALLS_COUNT_QUERY_FAILED = "Could not count calls since the last login"
    PROFILE_UPDATE_FAILED = "Could not update the staff profile"
    OFFICE_ADMIN_REQUIRED = "This view is only available to the office admin."
