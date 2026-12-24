"""Domain enumerations. Single source of truth for every coded value.

All are `StrEnum`, so members compare equal to (and serialise as) their string
value, which is what Supabase and Vapi exchange.
"""

from __future__ import annotations

from enum import StrEnum


class ConsentStatus(StrEnum):
    GRANTED = "granted"
    DECLINED = "declined"
    WITHDRAWN = "withdrawn"
    UNCLEAR = "unclear"
    NOT_OBTAINED = "not_obtained"


class CallbackConsentStatus(StrEnum):
    GRANTED = "granted"
    DECLINED = "declined"
    NOT_ASKED = "not_asked"


class CallPurpose(StrEnum):
    APPOINTMENT_REQUEST = "appointment_request"
    CANCELLATION = "cancellation"
    RESCHEDULING = "rescheduling"
    EMERGENCY = "emergency"
    BILLING = "billing"
    GENERAL_INQUIRY = "general_inquiry"
    STAFF_MESSAGE = "staff_message"
    CALLBACK_REQUEST = "callback_request"
    SPAM = "spam"
    WRONG_NUMBER = "wrong_number"
    OTHER = "other"


class PatientType(StrEnum):
    NEW_PATIENT = "new_patient"
    EXISTING_PATIENT = "existing_patient"
    UNKNOWN = "unknown"


class CallerRelationship(StrEnum):
    SELF = "self"
    PARENT = "parent"
    SPOUSE = "spouse"
    CAREGIVER = "caregiver"
    OTHER = "other"
    UNKNOWN = "unknown"


class AppointmentChangeType(StrEnum):
    CANCELLATION = "cancellation"
    RESCHEDULING = "rescheduling"
    NOT_APPLICABLE = "not_applicable"
    UNKNOWN = "unknown"


class CallPriority(StrEnum):
    """Priority stored on the call record."""

    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class TaskPriority(StrEnum):
    """Priority stored on the follow-up task (display casing).

    Urgent is emergency calls only; High/Medium/Low come from the due date.
    NORMAL is retained for rows written before the tier change; nothing new
    writes it.
    """

    URGENT = "Urgent"
    HIGH = "High"
    MEDIUM = "Medium"
    NORMAL = "Normal"
    LOW = "Low"


class FollowUpStatus(StrEnum):
    """Follow-up state tracked on the call record."""

    NEW = "New"
    TO_DO = "To-Do"
    IN_PROGRESS = "In Progress"
    RESOLVED = "Resolved"
    NOT_APPLICABLE = "Not applicable"


class TaskStatus(StrEnum):
    TO_DO = "To-Do"
    IN_PROGRESS = "In Progress"
    COMPLETE = "Complete"


class DashboardPeriod(StrEnum):
    """Reporting periods offered by the dashboard."""

    TODAY = "today"
    LAST_24_HOURS = "24h"
    LAST_7_DAYS = "week"
    THIS_MONTH = "month"
    PILOT_SO_FAR = "pilot"
    CUSTOM = "custom"


class ApiTag(StrEnum):
    AUTH = "Authentication"
    OFFICE = "Office"
    CALLS = "Calls"
    FOLLOW_UP_TASKS = "Follow-up tasks"
    VAPI = "Vapi webhook"
    SYSTEM = "System"
    USERS = "User management"


class CallDirection(StrEnum):
    INBOUND = "inbound"
    OUTBOUND = "outbound"


class CallStatus(StrEnum):
    COMPLETED = "completed"


class VapiMessageType(StrEnum):
    END_OF_CALL_REPORT = "end-of-call-report"


class StaffRole(StrEnum):
    """Staff roles stored on `profiles.role` (see the roles migration)."""

    OFFICE_ADMIN = "Office_Admin"
    FRONT_DESK = "Front_Desk"


class AuditEventType(StrEnum):
    LOGIN_SUCCEEDED = "login_succeeded"
    LOGIN_FAILED = "login_failed"
    LOGOUT = "logout"
    USER_CREATED = "user_created"
    USER_UPDATED = "user_updated"
    USER_INACTIVATED = "user_inactivated"
    USER_REACTIVATED = "user_reactivated"
    TEMPORARY_PASSWORD_ISSUED = "temporary_password_issued"
    PASSWORD_CHANGED = "password_changed"
    PDF_DOWNLOADED = "pdf_downloaded"
