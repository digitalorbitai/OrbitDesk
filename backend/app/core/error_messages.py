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
