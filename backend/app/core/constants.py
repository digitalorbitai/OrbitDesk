"""Application-wide constants (no behaviour)."""

from __future__ import annotations

from datetime import date
from typing import Final

# --- Business rules ---------------------------------------------------------
URGENT_APPOINTMENT_WINDOW_HOURS: Final = 48
SECONDS_PER_HOUR: Final = 60 * 60
URGENT_APPOINTMENT_WINDOW_SECONDS: Final = URGENT_APPOINTMENT_WINDOW_HOURS * SECONDS_PER_HOUR
# Due within this window of "now" a task is High; between this and the urgent
# window it is Medium; beyond the urgent window it is Low.
HIGH_PRIORITY_WINDOW_HOURS: Final = 24
HIGH_PRIORITY_WINDOW_SECONDS: Final = HIGH_PRIORITY_WINDOW_HOURS * SECONDS_PER_HOUR
# Weekdays the front desk does not work (Python weekday numbers: Monday 0 ..
# Sunday 6). The clinic is open Monday-Saturday, so only Sunday is closed.
# A task whose due date falls on, or just after, a closed day gets its
# priority bumped one tier on the last open day before the due date, so staff
# see it while they are still in the office instead of only after the gap.
OFFICE_CLOSED_WEEKDAYS: Final = frozenset({6})
# Recurring full-day holiday closures, as (month, day). Time on these days
# does not count toward the 24/48-hour priority windows: staff cannot act
# while the clinic is closed, so a Monday appointment after the Christmas
# closure is not "beyond 48 hours" merely because of the calendar gap.
OFFICE_HOLIDAY_MONTH_DAYS: Final = frozenset({(1, 1), (12, 25), (12, 26)})
# One-off full-day closures beyond the recurring holidays and Sundays.
# The clinic is closed for the Christmas holidays Dec 25-27, 2026; Dec 27
# is a Sunday, listed here so its hours are excluded from the priority
# windows as part of the holiday closure, not only as a regular Sunday.
# Add future one-off closures here as the clinic confirms them.
OFFICE_CLOSED_DATES: Final = frozenset({date(2026, 12, 27)})

# --- Placeholders written to the database -----------------------------------
NOT_PROVIDED: Final = "Not provided"
UNKNOWN_CALLER: Final = "Unknown caller"
DEFAULT_TASK_SUBJECT: Final = "Patient request"

# --- Vapi -------------------------------------------------------------------
# Vapi structured output that carries the call analysis.
VAPI_STRUCTURED_OUTPUT_ID: Final = "c0273a68-cc9a-4a26-8c2e-05957923b236"
# Obsolete duplicate output, removable via scripts/manage_vapi_structured_output.py.
VAPI_DUPLICATE_STRUCTURED_OUTPUT_ID: Final = "421911e6-c36a-401e-b800-ea183de997ba"
VAPI_API_BASE_URL: Final = "https://api.vapi.ai"
VAPI_STRUCTURED_OUTPUT_PATH: Final = "/structured-output"
VAPI_STRUCTURED_OUTPUT_NAME: Final = "Dental Call Analysis"
VAPI_STRUCTURED_OUTPUT_DESCRIPTION: Final = (
    "Extracts consent status and factual caller, patient, service and appointment "
    "details from dental receptionist calls. Business rules, priority, follow-up "
    "decisions and outcome classification are handled by the application."
)
VAPI_HTTP_TIMEOUT_SECONDS: Final = 30

# --- HTTP -------------------------------------------------------------------
VAPI_WEBHOOK_PATH: Final = "/api/vapi/webhook"
HEALTH_PATH: Final = "/health"
HEALTH_STATUS_OK: Final = "ok"
BEARER_SCHEME: Final = "Bearer"
AUTHORIZATION_HEADER: Final = "authorization"
API_TITLE: Final = "Dental Receptionist API"
API_VERSION: Final = "0.2.0"

# --- Dashboard APIs -----------------------------------------------------------
API_V1_PREFIX: Final = "/api/v1"
AUTH_PATH: Final = "/auth"
CALLS_PATH: Final = "/calls"
FOLLOW_UP_TASKS_PATH: Final = "/follow-up-tasks"
OFFICE_SETTINGS_PATH: Final = "/office-settings"
USERS_PATH: Final = "/users"
PASSWORD_MIN_LENGTH: Final = 12
TEMPORARY_PASSWORD_LENGTH: Final = 16
AUDIT_LOG_LIMIT: Final = 500
SUPABASE_SCHEMA: Final = "orbitdesk"
DASHBOARD_CALL_LIMIT: Final = 2000
DEFAULT_PRACTICE_NAME: Final = "Dental Office"
# Reporting periods and displayed times use the clinic's time zone.
REPORTING_TIME_ZONE: Final = "America/Toronto"
WEEK_PERIOD_DAYS: Final = 7
# Sharma pilot reporting starts Dec 23, 2026 at 5:00 p.m. Toronto, when
# forwarding was already on and real patient calls arrived. Remove the Pilot
# so far period after the pilot; do not reuse this timestamp for another clinic.
PILOT_START_AT: Final = "2026-12-23T17:00:00"
DAY_PERIOD_HOURS: Final = 24
DEFAULT_CORS_ORIGIN: Final = "http://localhost:3000"
SELECT_ALL_COLUMNS: Final = "*"

API_DESCRIPTION: Final = (
    "Backend for the dental AI receptionist.\n\n"
    "* **Vapi webhook** - receives end-of-call reports from Vapi and stores calls and follow-up tasks.\n"
    "* **Dashboard APIs** (`/api/v1`) - used by the staff dashboard. Sign in with "
    "`POST /api/v1/auth/login`, then send the returned `access_token` as "
    "`Authorization: Bearer <token>` on every other request.\n\n"
    "Dashboard data is read with the signed-in staff member's own credentials, so "
    "Supabase row-level security applies to every request."
)

# --- Vapi payload keys read outside the typed models ---------------------------
PAYLOAD_MESSAGE_KEY: Final = "message"
PAYLOAD_TYPE_KEY: Final = "type"
STRUCTURED_OUTPUT_RESULT_KEY: Final = "result"
