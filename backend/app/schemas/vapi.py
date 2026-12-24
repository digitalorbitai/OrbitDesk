"""Inbound Vapi webhook payload models (only the fields we use).

Models are lenient (unknown fields ignored, everything optional) because the
payload comes from a third party. Text values are normalised with `as_text`.
"""

from __future__ import annotations

from typing import Annotated, Any

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field

from app.domain.call_rules import as_text


def _none_to_empty(value: Any) -> Any:
    return {} if value is None else value


Text = Annotated[str | None, BeforeValidator(as_text)]
# Nested objects Vapi may send as null: treat as empty.
Nested = BeforeValidator(_none_to_empty)


class _VapiModel(BaseModel):
    model_config = ConfigDict(extra="ignore", populate_by_name=True)


class VapiCustomer(_VapiModel):
    number: Text = None
    name: Text = None


class VapiPhoneNumber(_VapiModel):
    number: Text = None


class VapiArtifact(_VapiModel):
    transcript: Text = None
    structured_outputs: Annotated[dict[str, Any], Nested] | None = Field(
        default=None, alias="structuredOutputs"
    )


class VapiCall(_VapiModel):
    id: Text = None
    status: Text = None
    direction: Text = None
    from_number: Text = Field(default=None, alias="from")
    started_at: Text = Field(default=None, alias="startedAt")
    ended_at: Text = Field(default=None, alias="endedAt")
    created_at: Text = Field(default=None, alias="createdAt")
    customer: Annotated[VapiCustomer, Nested] = Field(default_factory=VapiCustomer)
    phone_number: Annotated[VapiPhoneNumber, Nested] = Field(
        default_factory=VapiPhoneNumber, alias="phoneNumber"
    )
    artifact: Annotated[VapiArtifact, Nested] = Field(default_factory=VapiArtifact)


class VapiEndOfCallMessage(_VapiModel):
    started_at: Text = Field(default=None, alias="startedAt")
    ended_at: Text = Field(default=None, alias="endedAt")
    call: Annotated[VapiCall, Nested] = Field(default_factory=VapiCall)
    artifact: Annotated[VapiArtifact, Nested] = Field(default_factory=VapiArtifact)


class CallAnalysis(_VapiModel):
    """The `result` of our Vapi structured output (see manage_vapi_structured_output)."""

    consent_status: Text = Field(default=None, alias="consentStatus")
    callback_consent: Text = Field(default=None, alias="callbackConsent")
    call_purpose: Text = Field(default=None, alias="callPurpose")
    patient_name: Text = Field(default=None, alias="patientName")
    patient_phone: Text = Field(default=None, alias="patientPhone")
    patient_type: Text = Field(default=None, alias="patientType")
    caller_relationship: Text = Field(default=None, alias="callerRelationship")
    service_requested: Text = Field(default=None, alias="serviceRequested")
    reason_for_visit: Text = Field(default=None, alias="reasonForVisit")
    preferred_appointment_datetime: Text = Field(default=None, alias="preferredAppointmentDateTime")
    secondary_preferred_appointment_datetime: Text = Field(default=None, alias="secondaryPreferredAppointmentDateTime")
    preferred_callback_time: Text = Field(default=None, alias="preferredCallbackTime")
    existing_appointment_datetime: Text = Field(default=None, alias="existingAppointmentDateTime")
    appointment_change_type: Text = Field(default=None, alias="appointmentChangeType")
    unanswered_question: Text = Field(default=None, alias="unansweredQuestion")
    staff_message_detail: Text = Field(default=None, alias="staffMessageDetail")
    expected_arrival_time: Text = Field(default=None, alias="expectedArrivalTime")
