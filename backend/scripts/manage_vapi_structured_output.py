"""Manage the Vapi structured output used for call analysis.

Usage (from backend/):
    python -m scripts.manage_vapi_structured_output list
    python -m scripts.manage_vapi_structured_output update
    python -m scripts.manage_vapi_structured_output delete-duplicate

Requires VAPI_PRIVATE_API_KEY (and VAPI_ASSISTANT_ID for `update`) in the
environment or backend/.env.
"""

from __future__ import annotations

import json
import sys
from collections.abc import Callable
from enum import StrEnum
from typing import Any

import httpx

from app.core.config import EnvVar, env
from app.core.constants import (
    BEARER_SCHEME,
    VAPI_API_BASE_URL,
    VAPI_DUPLICATE_STRUCTURED_OUTPUT_ID,
    VAPI_HTTP_TIMEOUT_SECONDS,
    VAPI_STRUCTURED_OUTPUT_DESCRIPTION,
    VAPI_STRUCTURED_OUTPUT_ID,
    VAPI_STRUCTURED_OUTPUT_NAME,
    VAPI_STRUCTURED_OUTPUT_PATH,
)
from app.domain.enums import (
    AppointmentChangeType,
    CallbackConsentStatus,
    CallerRelationship,
    CallPurpose,
    ConsentStatus,
    PatientType,
)

COLLECTION_URL = f"{VAPI_API_BASE_URL}{VAPI_STRUCTURED_OUTPUT_PATH}"
STRUCTURED_OUTPUT_TYPE = "ai"
SCHEMA_OVERRIDE_PARAM = "schemaOverride"


class Command(StrEnum):
    LIST = "list"
    UPDATE = "update"
    DELETE_DUPLICATE = "delete-duplicate"


def _string_field(description: str, options: type[StrEnum] | None = None) -> dict[str, Any]:
    field: dict[str, Any] = {"type": "string"}
    if options is not None:
        field["enum"] = [member.value for member in options]
    field["description"] = description
    return field


# Field names are Vapi-facing JSON keys and must match schemas.vapi.CallAnalysis aliases.
SCHEMA_PROPERTIES: dict[str, dict[str, Any]] = {
    "consentStatus": _string_field(
        "The caller's consent status for AI transcription and processing after the opening disclosure and question. Use granted if the caller says yes, okay, ok, right, hmm, or another acknowledgement; asks a question; or explains the reason for calling. If there is silence, the assistant asks once how it can help: use granted if the caller then asks a question or makes a request, and declined if silence continues. Use declined only if the caller explicitly says no, asks for a human, or remains silent after that one prompt. Use withdrawn if consent is later revoked and not_obtained if the opening disclosure/question never occurred.",
        ConsentStatus,
    ),
    "callbackConsent": _string_field(
        "Separate consent for a front-desk callback when AI transcription/processing consent was declined or withdrawn. Use granted only if the caller agrees to a front-desk callback at the confirmed calling number or at an alternate number they provide. Use declined if they refuse that callback offer, and not_asked if AI consent was granted or the callback offer was not made.",
        CallbackConsentStatus,
    ),
    "callPurpose": _string_field(
        "The main reason for the call, based on what the caller actually said. If the caller first asks to cancel an existing appointment and then wants front-desk help rebooking another date/time, use cancellation (not rescheduling); capture the rebooking preference in preferredAppointmentDateTime and any alternative in secondaryPreferredAppointmentDateTime.",
        CallPurpose,
    ),
    "patientName": _string_field(
        "The caller's or patient's full name, if provided. Use an empty string if not provided."
    ),
    "patientPhone": _string_field(
        "The final callback number. The assistant reads back the number the caller is calling from and asks whether it is the correct callback number. If the caller confirms it, output that calling number exactly. If the caller says it is not correct and dictates a different callback number, output that alternate number after the assistant reads it back for confirmation. If caller ID is unavailable, output the dictated and confirmed number. This applies in every flow, including appointment, reschedule, cancellation, staff message, general enquiry, urgent, and consent-declined callback flows. Use an empty string only if no callback number was confirmed or provided."
    ),
    "patientType": _string_field(
        "Whether the caller identifies as a new or existing patient. Use unknown if not established.",
        PatientType,
    ),
    "callerRelationship": _string_field(
        "The relationship of the caller to the patient. Use self if the caller is the patient. Use parent, spouse or caregiver where explicitly established. Use other for another identified relationship and unknown if not established.",
        CallerRelationship,
    ),
    "serviceRequested": _string_field(
        "The dental service or treatment the caller asks about or requests. Use an empty string if not applicable or not provided."
    ),
    "reasonForVisit": _string_field(
        "The symptoms, dental concern, or reason the patient wants to visit the clinic, based on what the caller actually said. Do not infer a diagnosis. Use an empty string if not provided."
    ),
    "preferredAppointmentDateTime": _string_field(
        "The caller's PRIMARY preferred date and time for a new appointment, a rescheduled appointment, or rebooking after a cancellation request (the first preference given). Capture the date/time as stated, resolving relative dates when possible. Do not put a secondary/alternative preference or callback times here. Use an empty string if not provided."
    ),
    "secondaryPreferredAppointmentDateTime": _string_field(
        "The caller's SECONDARY or alternative preferred date, time, or time window for a new appointment, a rescheduled appointment, or rebooking after a cancellation request, only if the caller offered or confirmed one in addition to the primary preference. Capture it as stated, resolving relative dates when possible; for a window such as 'after 3pm', keep that wording with the date. Do not repeat the primary preference here, and do not put callback times here. Use an empty string if no secondary preference was offered."
    ),
    "preferredCallbackTime": _string_field(
        "A specific time or time window the caller explicitly requests for a return call. Do not confuse this with an appointment preference. Use an empty string if not provided."
    ),
    "existingAppointmentDateTime": _string_field(
        "The date and time of an existing appointment that the caller wants to cancel or reschedule. Do not put a proposed alternative appointment here. Use an empty string if not provided."
    ),
    "unansweredQuestion": _string_field(
        "For a general inquiry only: the specific part of the caller's question that the AI could not answer from clinic information, in English. Use an empty string if the AI answered all questions, or if this was not a general inquiry. Do not invent a question."
    ),
    "appointmentChangeType": _string_field(
        "For an existing appointment change, identify whether the caller wants cancellation or rescheduling. If the caller asks to cancel and then wants help rebooking, use cancellation. Use not_applicable for calls unrelated to appointment changes, and unknown if the intent is unclear.",
        AppointmentChangeType,
    ),
    "staffMessageDetail": _string_field(
        "For a staff message, the specific message detail the caller wants the clinic team to receive, in English. Include running-late or other same-day appointment context when stated. Use an empty string if this was not a staff message or no specific message detail was provided."
    ),
    "expectedArrivalTime": _string_field(
        "For a caller running late for an appointment, the expected arrival time or delay exactly as stated by the caller. Use an empty string if not applicable or not provided."
    ),
}

SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "properties": SCHEMA_PROPERTIES,
    "required": list(SCHEMA_PROPERTIES),
}


def _headers() -> dict[str, str]:
    key = env(EnvVar.VAPI_PRIVATE_API_KEY)
    if not key:
        raise SystemExit(f"{EnvVar.VAPI_PRIVATE_API_KEY} is missing.")
    return {"Authorization": f"{BEARER_SCHEME} {key}"}


def list_outputs() -> None:
    response = httpx.get(COLLECTION_URL, headers=_headers(), timeout=VAPI_HTTP_TIMEOUT_SECONDS)
    response.raise_for_status()
    print("STRUCTURED OUTPUTS IN VAPI\n" + "-" * 32)
    print(json.dumps(response.json(), indent=2))


def update_output() -> None:
    assistant_id = env(EnvVar.VAPI_ASSISTANT_ID)
    if not assistant_id:
        raise SystemExit(f"{EnvVar.VAPI_ASSISTANT_ID} is missing.")
    payload = {
        "name": VAPI_STRUCTURED_OUTPUT_NAME,
        "type": STRUCTURED_OUTPUT_TYPE,
        "assistantIds": [assistant_id],
        "description": VAPI_STRUCTURED_OUTPUT_DESCRIPTION,
        "schema": SCHEMA,
    }
    response = httpx.patch(
        f"{COLLECTION_URL}/{VAPI_STRUCTURED_OUTPUT_ID}",
        params={SCHEMA_OVERRIDE_PARAM: "true"},
        headers=_headers(),
        json=payload,
        timeout=VAPI_HTTP_TIMEOUT_SECONDS,
    )
    if response.is_error:
        raise SystemExit(f"Vapi update failed ({response.status_code}): {response.text}")
    result = response.json()
    print("Structured Output updated successfully.")
    print("Name:", result.get("name"))
    print("ID:", result.get("id"))
    print("Fields:", len(SCHEMA_PROPERTIES))
    print("Linked assistant:", assistant_id)


def delete_duplicate() -> None:
    if VAPI_DUPLICATE_STRUCTURED_OUTPUT_ID == VAPI_STRUCTURED_OUTPUT_ID:
        raise SystemExit("Safety check failed: IDs match.")
    print("Deleting duplicate Structured Output...")
    response = httpx.delete(
        f"{COLLECTION_URL}/{VAPI_DUPLICATE_STRUCTURED_OUTPUT_ID}",
        headers=_headers(),
        timeout=VAPI_HTTP_TIMEOUT_SECONDS,
    )
    if response.is_error:
        raise SystemExit(f"Vapi API Error ({response.status_code}): {response.text}")
    print("SUCCESS: Duplicate deleted!")
    print("Deleted ID:", response.json().get("id"))
    print("Preserved ID:", VAPI_STRUCTURED_OUTPUT_ID)


COMMANDS: dict[Command, Callable[[], None]] = {
    Command.LIST: list_outputs,
    Command.UPDATE: update_output,
    Command.DELETE_DUPLICATE: delete_duplicate,
}


def main(argv: list[str]) -> None:
    try:
        command = Command(argv[1]) if len(argv) == 2 else None
    except ValueError:
        command = None
    if command is None:
        raise SystemExit(__doc__)
    COMMANDS[command]()


if __name__ == "__main__":
    main(sys.argv)
