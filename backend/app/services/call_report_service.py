"""Use case: persist a Vapi end-of-call report (calls + follow-up tasks).

Framework-agnostic: returns a `ServiceResult` and knows nothing about HTTP
beyond the status code it wants reported.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime, timezone
from http import HTTPStatus

from app.core.constants import (
    STRUCTURED_OUTPUT_RESULT_KEY,
    DEFAULT_TASK_SUBJECT,
    NOT_PROVIDED,
    UNKNOWN_CALLER,
    VAPI_STRUCTURED_OUTPUT_ID,
)
from app.core.error_messages import ErrorMessage
from app.domain import messages
from app.domain.call_rules import (
    BusinessDecision,
    build_call_summary,
    build_follow_up_action,
    compute_due_at,
    compute_duration_seconds,
    compute_task_priority,
    first_not_none,
    get_business_decision,
    is_time_sensitive_staff_message,
    is_urgent_procedure,
    normalize_callback_consent,
    normalize_consent,
    resolve_patient_phone,
    parse_datetime,
)
from app.domain.enums import CallbackConsentStatus, CallDirection, CallPurpose, CallStatus, ConsentStatus, FollowUpStatus, TaskPriority
from app.repositories.call_repository import CallRepository
from app.repositories.common import PersistenceError
from app.schemas.records import CallRecord, FollowUpTaskDetails, FollowUpTaskRecord
from app.schemas.responses import (
    ErrorResponse,
    FullStorageResponse,
    MinimalStorageResponse,
    ResponseModel,
)
from app.schemas.vapi import CallAnalysis, VapiEndOfCallMessage

logger = logging.getLogger(__name__)

# Fields kept when AI consent was not granted (reported back to the caller).
MINIMAL_STORED_FIELDS = ["patient_phone", "call_started_at"]
# Follow-up statuses set by staff that a redelivered report must not overwrite.
STAFF_MANAGED_STATUSES = (FollowUpStatus.IN_PROGRESS, FollowUpStatus.RESOLVED)


@dataclass(frozen=True)
class ServiceResult:
    status: HTTPStatus
    body: ResponseModel


def _error(message: ErrorMessage, status: HTTPStatus, call_id: int | None = None) -> ServiceResult:
    return ServiceResult(status, ErrorResponse(error=message, call_id=call_id))


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _extract_analysis(message: VapiEndOfCallMessage) -> tuple[CallAnalysis | None, dict]:
    """Return (parsed analysis, raw result dict) from the structured output."""
    outputs = first_not_none(
        message.call.artifact.structured_outputs, message.artifact.structured_outputs
    ) or {}
    output = outputs.get(VAPI_STRUCTURED_OUTPUT_ID)
    result = output.get(STRUCTURED_OUTPUT_RESULT_KEY) if isinstance(output, dict) else None
    if not isinstance(result, dict):
        return None, {}
    return CallAnalysis.model_validate(result), result


def process_end_of_call_report(
    message: VapiEndOfCallMessage, repository: CallRepository
) -> ServiceResult:
    call = message.call
    if not call.id:
        return _error(ErrorMessage.MISSING_CALL_ID, HTTPStatus.BAD_REQUEST)

    analysis, raw_analysis = _extract_analysis(message)
    if analysis is None:
        logger.warning("Structured Output missing: %s", call.id)

    # Consent first: no affirmative consent means minimal processing only.
    consent = normalize_consent(analysis.consent_status if analysis else None)
    started_at = first_not_none(message.started_at, call.started_at, call.created_at)
    ended_at = first_not_none(message.ended_at, call.ended_at)
    # Raw Vapi caller ID is only a safety net. Structured-output patientPhone
    # is the final callback number (confirmed calling number or alternate).
    vapi_caller_number = call.customer.number or call.from_number
    duration = compute_duration_seconds(started_at, ended_at)

    try:
        if consent != ConsentStatus.GRANTED:
            return _store_minimal(
                repository, call.id, consent, analysis or CallAnalysis(),
                vapi_caller_number, started_at, duration,
            )
        return _store_full(
            repository, message, analysis, raw_analysis, consent,
            vapi_caller_number, started_at, duration,
        )
    except PersistenceError as exc:
        logger.error("Persistence failure (%s) for call %s", exc.operation, call.id)
        return _error(
            exc.client_message,
            HTTPStatus.INTERNAL_SERVER_ERROR,
            exc.call_id,
        )


def _store_minimal(
    repository: CallRepository,
    vapi_call_id: str,
    consent: ConsentStatus,
    analysis: CallAnalysis,
    vapi_caller_number: str | None,
    started_at: str | None,
    duration: int | None,
) -> ServiceResult:
    logger.info("Minimal storage applied. Consent: %s %s", consent, vapi_call_id)

    callback_consent = normalize_callback_consent(analysis.callback_consent)
    # Structured patientPhone is final. The raw Vapi number only repairs an
    # empty/invalid structured value so an agreed callback is not dropped.
    patient_phone = resolve_patient_phone(analysis.patient_phone, vapi_caller_number)
    callback_requested = (
        callback_consent == CallbackConsentStatus.GRANTED
        and bool(patient_phone)
    )
    previous = repository.get_follow_up_status(vapi_call_id)
    if callback_requested and previous in STAFF_MANAGED_STATUSES:
        follow_up_status = FollowUpStatus(previous)
    elif callback_requested:
        follow_up_status = FollowUpStatus.NEW
    else:
        follow_up_status = FollowUpStatus.NOT_APPLICABLE

    # Only what the caller volunteered is kept, never AI-derived call details.
    # A separate, explicit callback consent lets staff see a callback task
    # without changing the declined AI-processing consent or storing a transcript.
    record = CallRecord(
        vapi_call_id=vapi_call_id,
        consent_status=consent,
        follow_up_status=follow_up_status,
        updated_at=_now(),
        caller_name=analysis.patient_name or NOT_PROVIDED,
        patient_name=analysis.patient_name or NOT_PROVIDED,
        patient_phone=patient_phone if callback_requested else None,
        call_started_at=started_at,
        call_duration_seconds=duration,
        call_purpose=CallPurpose.CALLBACK_REQUEST if callback_requested else None,
        summary=(
            "Front-desk callback requested; AI consent was not granted."
            if callback_requested else None
        ),
        requires_follow_up=callback_requested,
        follow_up_reason=(
            "Caller declined AI processing and explicitly agreed to a front-desk callback."
            if callback_requested else None
        ),
        suggested_action=(
            "Front-desk team to call the caller back."
            if callback_requested else None
        ),
        structured_analysis=(
            {"callbackConsent": CallbackConsentStatus.GRANTED.value}
            if callback_requested else None
        ),
    )
    saved = repository.upsert_call(record)

    if callback_requested:
        caller_name = analysis.patient_name or UNKNOWN_CALLER
        title = messages.TASK_TITLE_TEMPLATE.format(subject=CallPurpose.CALLBACK_REQUEST)
        description = (
            "Caller declined AI processing and explicitly agreed to a "
            "front-desk callback. Front-desk team to call the caller back."
        )
        repository.insert_follow_up_task_if_absent(
            FollowUpTaskRecord(
                call_id=saved.id,
                title=title,
                description=description,
                caller_name=caller_name,
                priority=TaskPriority.LOW,
                due_at=None,
            )
        )
        repository.update_follow_up_task_details(
            saved.id,
            FollowUpTaskDetails(
                title=title,
                description=description,
                caller_name=caller_name,
                priority=TaskPriority.LOW,
                due_at=None,
                updated_at=_now(),
            ),
        )
        logger.info("Minimal call record saved with callback task: %s", saved.id)
    else:
        # Remove any task tied to this call so earlier patient details do not linger.
        repository.delete_follow_up_tasks(saved.id)
        logger.info("Minimal call record saved. No follow-up task created: %s", saved.id)

    return ServiceResult(
        HTTPStatus.OK,
        MinimalStorageResponse(
            call_id=saved.id,
            consent_status=consent,
            stored_fields=MINIMAL_STORED_FIELDS,
            requires_follow_up=callback_requested,
            task_created=callback_requested,
        ),
    )


def _store_full(
    repository: CallRepository,
    message: VapiEndOfCallMessage,
    analysis: CallAnalysis | None,
    raw_analysis: dict,
    consent: ConsentStatus,
    vapi_caller_number: str | None,
    started_at: str | None,
    duration: int | None,
) -> ServiceResult:
    assert analysis is not None  # consent granted implies a structured output
    call = message.call
    vapi_call_id = call.id
    assert vapi_call_id is not None

    caller_name = analysis.patient_name or call.customer.name or UNKNOWN_CALLER
    transcript = message.artifact.transcript or call.artifact.transcript
    decision = get_business_decision(
        analysis.call_purpose,
        analysis.preferred_appointment_datetime,
        analysis.existing_appointment_datetime,
        started_at,
        analysis.unanswered_question,
    )
    due_at = compute_due_at(
        analysis.call_purpose,
        analysis.preferred_appointment_datetime,
        analysis.existing_appointment_datetime,
        analysis.preferred_callback_time,
        started_at,
    )
    # One priority, derived from the due date (same rule the dashboard
    # re-applies live on every read). Emergency calls and urgent procedures
    # are Urgent. The call itself carries no priority.
    task_priority = compute_task_priority(
        due_at,
        parse_datetime(started_at) or _now(),
        is_emergency=(analysis.call_purpose == CallPurpose.EMERGENCY),
        is_urgent_procedure=is_urgent_procedure(
            analysis.reason_for_visit, analysis.service_requested
        ),
        is_time_sensitive=is_time_sensitive_staff_message(
            analysis.call_purpose,
            analysis.existing_appointment_datetime,
            started_at,
        ),
    )

    # Keep staff-managed status if the call was already being worked on.
    previous = repository.get_follow_up_status(vapi_call_id)
    if previous in STAFF_MANAGED_STATUSES:
        follow_up_status = FollowUpStatus(previous)
    elif decision.requires_follow_up:
        follow_up_status = FollowUpStatus.NEW
    else:
        follow_up_status = FollowUpStatus.NOT_APPLICABLE

    record = CallRecord(
        vapi_call_id=vapi_call_id,
        consent_status=consent,
        follow_up_status=follow_up_status,
        updated_at=_now(),
        caller_name=caller_name,
        patient_name=analysis.patient_name,
        # Privacy-minimal: retain the final callback number only when staff
        # follow-up is required. A fully answered enquiry does not need it.
        patient_phone=(
            resolve_patient_phone(analysis.patient_phone, vapi_caller_number)
            if decision.requires_follow_up
            else None
        ),
        patient_type=analysis.patient_type,
        caller_relationship=analysis.caller_relationship,
        call_started_at=started_at,
        call_duration_seconds=duration,
        # endedReason is not a call status.
        call_status=first_not_none(call.status, CallStatus.COMPLETED),
        call_type=call.direction or (CallDirection.INBOUND if call.phone_number.number else None),
        summary=build_call_summary(
            analysis.call_purpose,
            analysis.patient_type,
            analysis.preferred_appointment_datetime,
            analysis.secondary_preferred_appointment_datetime,
            analysis.existing_appointment_datetime,
            analysis.staff_message_detail or analysis.reason_for_visit,
            started_at,
            analysis.expected_arrival_time,
        ),
        transcript=transcript,
        call_purpose=analysis.call_purpose,
        service_requested=analysis.service_requested,
        reason_for_visit=analysis.reason_for_visit,
        preferred_appointment_datetime=analysis.preferred_appointment_datetime,
        preferred_callback_time=analysis.preferred_callback_time,
        existing_appointment_datetime=analysis.existing_appointment_datetime,
        appointment_change_type=analysis.appointment_change_type,
        requires_follow_up=decision.requires_follow_up,
        follow_up_reason=decision.follow_up_reason,
        suggested_action=decision.suggested_action,
        structured_analysis=raw_analysis,
    )
    saved = repository.upsert_call(record)
    logger.info("Call saved: %s", saved.id)

    if decision.requires_follow_up:
        _upsert_follow_up_task(repository, saved.id, analysis, caller_name, decision, due_at, task_priority, started_at)
        logger.info("Follow-up task saved: %s", saved.id)
    else:
        logger.info("No follow-up required: %s", saved.id)

    return ServiceResult(
        HTTPStatus.OK,
        FullStorageResponse(
            call_id=saved.id,
            vapi_call_id=saved.vapi_call_id,
            consent_status=consent,
            requires_follow_up=decision.requires_follow_up,
            task_created_or_updated=decision.requires_follow_up,
            structured_output_received=True,
        ),
    )


def _upsert_follow_up_task(
    repository: CallRepository,
    call_id: int,
    analysis: CallAnalysis,
    caller_name: str,
    decision: BusinessDecision,
    due_at: datetime | None,
    task_priority: TaskPriority,
    started_at: str | None = None,
) -> None:
    subject = analysis.call_purpose or analysis.service_requested or DEFAULT_TASK_SUBJECT
    title = messages.TASK_TITLE_TEMPLATE.format(subject=subject)
    description = build_follow_up_action(
        analysis.call_purpose,
        analysis.service_requested,
        analysis.preferred_appointment_datetime,
        analysis.preferred_callback_time,
        analysis.existing_appointment_datetime,
        decision.suggested_action,
        analysis.unanswered_question,
        analysis.secondary_preferred_appointment_datetime,
        analysis.staff_message_detail or analysis.reason_for_visit,
        started_at,
        analysis.expected_arrival_time,
    )
    repository.insert_follow_up_task_if_absent(
        FollowUpTaskRecord(
            call_id=call_id,
            title=title,
            description=description,
            caller_name=caller_name,
            priority=task_priority,
            due_at=due_at,
        )
    )
    # Refresh details without resetting staff-managed status/assignee/completion.
    repository.update_follow_up_task_details(
        call_id,
        FollowUpTaskDetails(
            title=title,
            description=description,
            caller_name=caller_name,
            priority=task_priority,
            due_at=due_at,
            updated_at=_now(),
        ),
    )

