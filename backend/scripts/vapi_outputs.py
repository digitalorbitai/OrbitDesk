"""Manage the Vapi structured output used for call analysis.

Usage (from backend/):
    python -m scripts.vapi_outputs list
    python -m scripts.vapi_outputs update
    python -m scripts.vapi_outputs delete-duplicate

Replaces create-vapi-output.js, list-structured-outputs.js and
delete-duplicate-output.js. Requires VAPI_PRIVATE_API_KEY (and
VAPI_ASSISTANT_ID for `update`) in the environment or backend/.env.
"""

from __future__ import annotations

import json
import os
import sys

import httpx
from dotenv import load_dotenv

load_dotenv()

BASE_URL = "https://api.vapi.ai/structured-output"
STRUCTURED_OUTPUT_ID = "c0273a68-cc9a-4a26-8c2e-05957923b236"
DUPLICATE_ID = "421911e6-c36a-401e-b800-ea183de997ba"

CONSENT = ["granted", "declined", "withdrawn", "unclear", "not_obtained"]

SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "consentStatus": {
            "type": "string",
            "enum": CONSENT,
            "description": "The caller's consent status for AI transcription and processing. Use granted only after clear affirmative consent. Use declined if the caller refuses, withdrawn if consent is revoked, unclear if the response remains ambiguous, and not_obtained if consent was never established.",
        },
        "callPurpose": {
            "type": "string",
            "enum": [
                "appointment_request", "cancellation", "rescheduling", "emergency",
                "billing", "general_inquiry", "staff_message", "callback_request",
                "spam", "wrong_number", "other",
            ],
            "description": "The main reason for the call, based on what the caller actually said.",
        },
        "patientName": {
            "type": "string",
            "description": "The caller's or patient's full name, if provided. Use an empty string if not provided.",
        },
        "patientPhone": {
            "type": "string",
            "description": "The phone number explicitly provided or confirmed by the caller for follow-up. Do not assume the caller ID is correct. Use an empty string if not provided.",
        },
        "patientType": {
            "type": "string",
            "enum": ["new_patient", "existing_patient", "unknown"],
            "description": "Whether the caller identifies as a new or existing patient. Use unknown if not established.",
        },
        "callerRelationship": {
            "type": "string",
            "enum": ["self", "parent", "spouse", "caregiver", "other", "unknown"],
            "description": "The relationship of the caller to the patient. Use self if the caller is the patient. Use parent, spouse or caregiver where explicitly established. Use other for another identified relationship and unknown if not established.",
        },
        "serviceRequested": {
            "type": "string",
            "description": "The dental service or treatment the caller asks about or requests. Use an empty string if not applicable or not provided.",
        },
        "reasonForVisit": {
            "type": "string",
            "description": "The symptoms, dental concern, or reason the patient wants to visit the clinic, based on what the caller actually said. Do not infer a diagnosis. Use an empty string if not provided.",
        },
        "preferredAppointmentDateTime": {
            "type": "string",
            "description": "The caller's preferred date and time for a new appointment. Capture the date/time as stated, resolving relative dates when possible. Do not put callback times here. Use an empty string if not provided.",
        },
        "preferredCallbackTime": {
            "type": "string",
            "description": "A specific time or time window the caller explicitly requests for a return call. Do not confuse this with an appointment preference. Use an empty string if not provided.",
        },
        "existingAppointmentDateTime": {
            "type": "string",
            "description": "The date and time of an existing appointment that the caller wants to cancel or reschedule. Do not put a proposed alternative appointment here. Use an empty string if not provided.",
        },
        "appointmentChangeType": {
            "type": "string",
            "enum": ["cancellation", "rescheduling", "not_applicable", "unknown"],
            "description": "For an existing appointment change, identify whether the caller wants cancellation or rescheduling. Use not_applicable for calls unrelated to appointment changes, and unknown if the intent is unclear.",
        },
    },
    "required": [
        "consentStatus", "callPurpose", "patientName", "patientPhone", "patientType",
        "callerRelationship", "serviceRequested", "reasonForVisit",
        "preferredAppointmentDateTime", "preferredCallbackTime",
        "existingAppointmentDateTime", "appointmentChangeType",
    ],
}


def _headers() -> dict[str, str]:
    key = os.environ.get("VAPI_PRIVATE_API_KEY")
    if not key:
        raise SystemExit("VAPI_PRIVATE_API_KEY is missing.")
    return {"Authorization": f"Bearer {key}"}


def list_outputs() -> None:
    response = httpx.get(BASE_URL, headers=_headers(), timeout=30)
    response.raise_for_status()
    print("STRUCTURED OUTPUTS IN VAPI\n" + "-" * 32)
    print(json.dumps(response.json(), indent=2))


def update_output() -> None:
    assistant_id = os.environ.get("VAPI_ASSISTANT_ID")
    if not assistant_id:
        raise SystemExit("VAPI_ASSISTANT_ID is missing.")
    payload = {
        "name": "Dental Call Analysis",
        "type": "ai",
        "assistantIds": [assistant_id],
        "description": "Extracts consent status and factual caller, patient, service and appointment details from dental receptionist calls. Business rules, priority, follow-up decisions and outcome classification are handled by the application.",
        "schema": SCHEMA,
    }
    response = httpx.patch(
        f"{BASE_URL}/{STRUCTURED_OUTPUT_ID}",
        params={"schemaOverride": "true"},
        headers=_headers(),
        json=payload,
        timeout=30,
    )
    if response.is_error:
        raise SystemExit(f"Vapi update failed ({response.status_code}): {response.text}")
    result = response.json()
    print("Structured Output updated successfully.")
    print("Name:", result.get("name"))
    print("ID:", result.get("id"))
    print("Fields:", len(SCHEMA["properties"]))
    print("Linked assistant:", assistant_id)


def delete_duplicate() -> None:
    if DUPLICATE_ID == STRUCTURED_OUTPUT_ID:
        raise SystemExit("Safety check failed: IDs match.")
    print("Deleting duplicate Structured Output...")
    response = httpx.delete(f"{BASE_URL}/{DUPLICATE_ID}", headers=_headers(), timeout=30)
    if response.is_error:
        raise SystemExit(f"Vapi API Error ({response.status_code}): {response.text}")
    print("SUCCESS: Duplicate deleted!")
    print("Deleted ID:", response.json().get("id"))
    print("Preserved ID:", STRUCTURED_OUTPUT_ID)


COMMANDS = {"list": list_outputs, "update": update_output, "delete-duplicate": delete_duplicate}

if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in COMMANDS:
        raise SystemExit(__doc__)
    COMMANDS[sys.argv[1]]()
