"""POST /api/vapi/webhook - Vapi end-of-call report handler."""

from __future__ import annotations

import hmac
import logging
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse

from . import settings
from .logic import (
    as_text,
    build_call_summary,
    build_follow_up_action,
    compute_duration_seconds,
    first_not_none,
    get_business_decision,
    normalize_consent,
)

logger = logging.getLogger("vapi_webhook")
router = APIRouter()


def get_db_factory():
    """Dependency returning a client factory, so tests can substitute a fake
    and the client is only built after the request is authenticated."""
    return settings.get_service_client


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _as_dict(value: Any) -> dict:
    return value if isinstance(value, dict) else {}


def _err(message: str, status: int, **extra: Any) -> JSONResponse:
    return JSONResponse({"error": message, **extra}, status_code=status)


def _first_row(response: Any) -> dict | None:
    data = getattr(response, "data", None)
    if isinstance(data, list):
        return data[0] if data else None
    return data or None


def process_end_of_call(message: dict, db: Any) -> JSONResponse:
    call = _as_dict(message.get("call"))
    customer = _as_dict(call.get("customer"))
    phone_number = _as_dict(call.get("phoneNumber"))
    artifact = _as_dict(message.get("artifact"))
    call_artifact = _as_dict(call.get("artifact"))

    vapi_call_id = call.get("id")
    if not vapi_call_id:
        return _err("Missing Vapi call ID", 400)

    # ---- Structured output -------------------------------------------------
    outputs = _as_dict(
        first_not_none(call_artifact.get("structuredOutputs"), artifact.get("structuredOutputs"))
    )
    structured_output = _as_dict(outputs.get(settings.STRUCTURED_OUTPUT_ID))
    result = structured_output.get("result")
    has_structured = isinstance(result, dict)
    structured: dict = result if has_structured else {}

    if not has_structured:
        logger.warning("Structured Output missing: %s", vapi_call_id)

    # Consent first: no affirmative consent means minimal processing only.
    consent_status = normalize_consent(structured.get("consentStatus"))
    consent_granted = consent_status == "granted"

    # Caller ID only; AI-extracted patientPhone is not used without consent.
    caller_phone = as_text(customer.get("number")) or as_text(call.get("from"))

    started_at = first_not_none(
        message.get("startedAt"), call.get("startedAt"), call.get("createdAt")
    )
    ended_at = first_not_none(message.get("endedAt"), call.get("endedAt"))
    duration = compute_duration_seconds(started_at, ended_at)

    # ---- Minimal storage: no affirmative consent -------------------------
    if not consent_granted:
        logger.info("Minimal storage applied. Consent: %s %s", consent_status, vapi_call_id)

        declined_name = as_text(structured.get("patientName"))
        declined_phone = as_text(structured.get("patientPhone"))

        minimal_record = {
            "vapi_call_id": vapi_call_id,
            "caller_phone": caller_phone,
            "caller_name": declined_name or "Not provided",
            "patient_name": declined_name or "Not provided",
            "patient_phone": declined_phone,
            "call_started_at": started_at,
            "consent_status": consent_status,
            "patient_type": None,
            "caller_relationship": None,
            "call_duration_seconds": duration,
            "call_status": None,
            "call_type": None,
            "summary": None,
            "transcript": None,
            "follow_up_status": "Not applicable",
            "call_purpose": None,
            "service_requested": None,
            "reason_for_visit": None,
            "preferred_appointment_datetime": None,
            "preferred_callback_time": None,
            "existing_appointment_datetime": None,
            "appointment_change_type": None,
            "appointment_outcome": None,
            "requires_follow_up": None,
            "follow_up_reason": None,
            "priority": None,
            "suggested_action": None,
            "structured_analysis": None,
            "updated_at": _now(),
        }

        return _save_minimal(db, minimal_record, consent_status)

    return _save_full(
        db,
        structured=structured,
        has_structured=has_structured,
        vapi_call_id=vapi_call_id,
        call=call,
        customer=customer,
        phone_number=phone_number,
        artifact=artifact,
        caller_phone=caller_phone,
        started_at=started_at,
        duration=duration,
        consent_status=consent_status,
    )


def _save_minimal(db: Any, record: dict, consent_status: str) -> JSONResponse:
    try:
        saved = _first_row(
            db.table("calls").upsert(record, on_conflict="vapi_call_id").execute()
        )
    except Exception as exc:  # noqa: BLE001
        logger.error("Minimal call save failed: %s", exc)
        saved = None
    if not saved:
        return _err("Could not save minimal call record", 500)

    # Remove any task tied to this call so earlier patient details do not linger.
    try:
        db.table("follow_up_tasks").delete().eq("call_id", saved["id"]).execute()
    except Exception as exc:  # noqa: BLE001
        logger.error("Existing task cleanup failed: %s", exc)
        return _err(
            "Call saved, but existing task cleanup failed", 500, callId=saved["id"]
        )

    logger.info("Minimal call record saved. No follow-up task created: %s", saved["id"])
    return JSONResponse(
        {
            "success": True,
            "callId": saved["id"],
            "consentStatus": consent_status,
            "minimalStorage": True,
            "storedFields": ["caller_phone", "call_started_at"],
            "requiresFollowUp": False,
            "taskCreated": False,
        }
    )


def _save_full(
    db: Any,
    *,
    structured: dict,
    has_structured: bool,
    vapi_call_id: str,
    call: dict,
    customer: dict,
    phone_number: dict,
    artifact: dict,
    caller_phone: str | None,
    started_at: str | None,
    duration: int | None,
    consent_status: str,
) -> JSONResponse:
    call_purpose = as_text(structured.get("callPurpose"))
    patient_name = as_text(structured.get("patientName"))
    patient_phone = as_text(structured.get("patientPhone"))
    patient_type = as_text(structured.get("patientType"))
    caller_relationship = as_text(structured.get("callerRelationship"))
    service_requested = as_text(structured.get("serviceRequested"))
    reason_for_visit = as_text(structured.get("reasonForVisit"))
    preferred_appointment = as_text(structured.get("preferredAppointmentDateTime"))
    preferred_callback = as_text(structured.get("preferredCallbackTime"))
    existing_appointment = as_text(structured.get("existingAppointmentDateTime"))
    appointment_change_type = as_text(structured.get("appointmentChangeType"))

    caller_name = patient_name or as_text(customer.get("name")) or "Unknown caller"
    transcript = as_text(artifact.get("transcript")) or as_text(
        _as_dict(call.get("artifact")).get("transcript")
    )

    summary = build_call_summary(call_purpose, patient_type)
    decision = get_business_decision(
        call_purpose, preferred_appointment, existing_appointment, started_at
    )

    call_type = as_text(call.get("direction")) or (
        "inbound" if phone_number.get("number") else None
    )

    # Keep staff-managed status if the call was already being worked on.
    try:
        existing = _first_row(
            db.table("calls")
            .select("id, follow_up_status")
            .eq("vapi_call_id", vapi_call_id)
            .limit(1)
            .execute()
        )
    except Exception as exc:  # noqa: BLE001
        logger.error("Call lookup failed: %s", exc)
        return _err("Could not check existing call", 500)

    previous_status = (existing or {}).get("follow_up_status")
    if previous_status in ("In Progress", "Resolved"):
        follow_up_status = previous_status
    elif decision.requires_follow_up:
        follow_up_status = "New"
    else:
        follow_up_status = "Not applicable"

    call_record = {
        "vapi_call_id": vapi_call_id,
        "caller_name": caller_name,
        "caller_phone": caller_phone,
        "patient_name": patient_name,
        "patient_phone": patient_phone,
        "patient_type": patient_type,
        "caller_relationship": caller_relationship,
        "consent_status": consent_status,
        "call_started_at": started_at,
        "call_duration_seconds": duration,
        # endedReason is not a call status.
        "call_status": first_not_none(call.get("status"), "completed"),
        "call_type": call_type,
        "summary": summary,
        "transcript": transcript,
        "follow_up_status": follow_up_status,
        "call_purpose": call_purpose,
        "service_requested": service_requested,
        "reason_for_visit": reason_for_visit,
        "preferred_appointment_datetime": preferred_appointment,
        "preferred_callback_time": preferred_callback,
        "existing_appointment_datetime": existing_appointment,
        "appointment_change_type": appointment_change_type,
        "appointment_outcome": None,
        "requires_follow_up": decision.requires_follow_up,
        "follow_up_reason": decision.follow_up_reason,
        "priority": decision.priority,
        "suggested_action": decision.suggested_action,
        "structured_analysis": structured,
        "updated_at": _now(),
    }

    try:
        saved = _first_row(
            db.table("calls").upsert(call_record, on_conflict="vapi_call_id").execute()
        )
    except Exception as exc:  # noqa: BLE001
        logger.error("Call save failed: %s", exc)
        saved = None
    if not saved:
        return _err("Could not save call", 500)

    logger.info("Call saved: %s", saved["id"])

    if decision.requires_follow_up:
        title = f"Follow up: {call_purpose or service_requested or 'Patient request'}"
        description = build_follow_up_action(
            call_purpose,
            service_requested,
            preferred_appointment,
            preferred_callback,
            existing_appointment,
            decision.suggested_action,
        )
        task_phone = patient_phone or caller_phone

        task_record = {
            "call_id": saved["id"],
            "title": title,
            "description": description,
            "caller_name": caller_name,
            "caller_phone": task_phone,
            "priority": decision.task_priority,
            "status": "To-Do",
            "due_at": None,
        }

        # Unique constraint on call_id prevents duplicate tasks.
        try:
            db.table("follow_up_tasks").upsert(
                task_record, on_conflict="call_id", ignore_duplicates=True
            ).execute()
        except Exception as exc:  # noqa: BLE001
            logger.error("Follow-up task insert failed: %s", exc)
            return _err("Call saved, but task creation failed", 500, callId=saved["id"])

        # Refresh details without resetting staff-managed status/assignee/completion.
        try:
            db.table("follow_up_tasks").update(
                {
                    "title": title,
                    "description": description,
                    "caller_name": caller_name,
                    "caller_phone": task_phone,
                    "priority": decision.task_priority,
                    "updated_at": _now(),
                }
            ).eq("call_id", saved["id"]).execute()
        except Exception as exc:  # noqa: BLE001
            logger.error("Follow-up task update failed: %s", exc)
            return _err("Call saved, but task update failed", 500, callId=saved["id"])

        logger.info("Follow-up task saved: %s", saved["id"])
    else:
        logger.info("No follow-up required: %s", saved["id"])

    return JSONResponse(
        {
            "success": True,
            "callId": saved["id"],
            "vapiCallId": saved.get("vapi_call_id", vapi_call_id),
            "consentStatus": consent_status,
            "minimalStorage": False,
            "requiresFollowUp": decision.requires_follow_up,
            "taskCreatedOrUpdated": decision.requires_follow_up,
            "structuredOutputReceived": has_structured,
        }
    )


@router.post("/api/vapi/webhook")
async def vapi_webhook(request: Request, db_factory: Any = Depends(get_db_factory)):
    try:
        secret = settings.webhook_secret()
        authorization = request.headers.get("authorization") or ""
        if not secret or not hmac.compare_digest(authorization, f"Bearer {secret}"):
            return _err("Unauthorized", 401)

        try:
            body = await request.json()
        except ValueError:
            return _err("Invalid JSON body", 400)

        message = _as_dict(body).get("message")
        if not isinstance(message, dict) or message.get("type") != "end-of-call-report":
            return JSONResponse({"received": True, "ignored": True})

        try:
            db = db_factory()
        except RuntimeError:
            return _err("Supabase configuration missing", 500)

        # supabase-py is synchronous; keep it off the event loop.
        return await run_in_threadpool(process_end_of_call, message, db)
    except Exception:  # noqa: BLE001
        logger.exception("Vapi webhook error")
        return _err("Webhook processing failed", 500)
