from app.core.constants import VAPI_STRUCTURED_OUTPUT_ID
from app.domain.enums import ConsentStatus
from app.schemas.vapi import CallAnalysis, VapiEndOfCallMessage


def test_message_tolerates_nulls_and_numbers():
    msg = VapiEndOfCallMessage.model_validate(
        {"startedAt": "2026-03-01T10:00:00Z", "call": {"id": 123, "customer": None, "artifact": None}}
    )
    assert msg.call.id == "123"
    assert msg.call.customer.number is None
    assert msg.call.artifact.structured_outputs is None


def test_message_reads_camel_case_aliases():
    msg = VapiEndOfCallMessage.model_validate(
        {"call": {"id": "c1", "from": " +10000000001 ", "phoneNumber": {"number": "+1"},
                  "artifact": {"structuredOutputs": {VAPI_STRUCTURED_OUTPUT_ID: {"result": {}}}}}}
    )
    assert msg.call.from_number == "+10000000001"
    assert msg.call.phone_number.number == "+1"
    assert VAPI_STRUCTURED_OUTPUT_ID in msg.call.artifact.structured_outputs


def test_analysis_trims_and_blanks_become_none():
    analysis = CallAnalysis.model_validate(
        {"consentStatus": "granted", "patientName": "  participant_001 ", "patientPhone": ""}
    )
    assert analysis.consent_status == ConsentStatus.GRANTED
    assert analysis.patient_name == "participant_001"
    assert analysis.patient_phone is None
