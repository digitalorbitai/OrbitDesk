"""Application-wide constants (no behaviour)."""

from __future__ import annotations

from typing import Final

# --- Business rules ---------------------------------------------------------
URGENT_APPOINTMENT_WINDOW_HOURS: Final = 48
SECONDS_PER_HOUR: Final = 60 * 60
URGENT_APPOINTMENT_WINDOW_SECONDS: Final = URGENT_APPOINTMENT_WINDOW_HOURS * SECONDS_PER_HOUR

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
VAPI_ROUTE_TAG: Final = "vapi"
API_TITLE: Final = "Dental Receptionist API"
API_VERSION: Final = "0.2.0"

# --- Vapi payload keys read outside the typed models ---------------------------
PAYLOAD_MESSAGE_KEY: Final = "message"
PAYLOAD_TYPE_KEY: Final = "type"
STRUCTURED_OUTPUT_RESULT_KEY: Final = "result"
