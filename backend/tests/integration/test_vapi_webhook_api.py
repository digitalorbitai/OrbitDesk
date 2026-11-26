import pytest
from fastapi.testclient import TestClient

from app.api.routes.vapi_webhook import get_client_factory
from app.core.config import EnvVar
from app.core.error_messages import ErrorMessage
from app.core.constants import VAPI_STRUCTURED_OUTPUT_ID, VAPI_WEBHOOK_PATH
from app.domain.enums import (
    CallPriority,
    CallPurpose,
    ConsentStatus,
    FollowUpStatus,
    TaskPriority,
    TaskStatus,
    VapiMessageType,
)
from app.main import app
from app.repositories.common import Table
from tests.fakes import FakeDB

SECRET = "test-secret"
OUTPUT_ID = VAPI_STRUCTURED_OUTPUT_ID
URL = VAPI_WEBHOOK_PATH


@pytest.fixture
def db():
    return FakeDB()


@pytest.fixture
def client(db, monkeypatch):
    monkeypatch.setenv(EnvVar.VAPI_WEBHOOK_SECRET, SECRET)
    app.dependency_overrides[get_client_factory] = lambda: (lambda: db)
    yield TestClient(app)
    app.dependency_overrides.clear()


def report(consent=ConsentStatus.GRANTED, purpose=CallPurpose.APPOINTMENT_REQUEST, **extra):
    result = {
        "consentStatus": consent, "callPurpose": purpose, "patientName": "participant_001",
        "patientPhone": "+10000000000", "patientType": "new_patient",
        "serviceRequested": "Cleaning", "preferredAppointmentDateTime": "2026-03-02T09:00:00Z",
        **extra,
    }
    return {
        "message": {
            "type": VapiMessageType.END_OF_CALL_REPORT,
            "startedAt": "2026-03-01T10:00:00Z", "endedAt": "2026-03-01T10:02:00Z",
            "call": {"id": "call_001", "customer": {"number": "+10000000001"}},
            "artifact": {"transcript": "hello", "structuredOutputs": {OUTPUT_ID: {"result": result}}},
        }
    }


AUTH = {"Authorization": f"Bearer {SECRET}"}


def test_unauthorized(client):
    assert client.post(URL, json=report()).status_code == 401
    assert client.post(URL, json=report(), headers={"Authorization": "Bearer nope"}).status_code == 401


def test_no_secret_configured_rejects(client, monkeypatch):
    monkeypatch.delenv(EnvVar.VAPI_WEBHOOK_SECRET)
    assert client.post(URL, json=report(), headers=AUTH).status_code == 401


def test_ignores_other_message_types(client):
    r = client.post(URL, json={"message": {"type": "status-update"}}, headers=AUTH)
    assert r.json() == {"received": True, "ignored": True}


def test_missing_call_id(client):
    body = report()
    del body["message"]["call"]["id"]
    assert client.post(URL, json=body, headers=AUTH).status_code == 400


def test_granted_creates_call_and_task(client, db):
    r = client.post(URL, json=report(), headers=AUTH)
    assert r.status_code == 200
    out = r.json()
    assert out["success"] and out["requiresFollowUp"] and not out["minimalStorage"]
    call = db.tables[Table.CALLS][0]
    assert call["priority"] == CallPriority.HIGH and call["follow_up_status"] == FollowUpStatus.NEW
    assert call["call_duration_seconds"] == 120 and call["transcript"] == "hello"
    task = db.tables[Table.FOLLOW_UP_TASKS][0]
    assert task["priority"] == TaskPriority.HIGH and task["status"] == TaskStatus.TO_DO
    assert task["caller_phone"] == "+10000000000"


def test_devanagari_name_is_saved_in_latin_with_the_original_kept(client, db):
    assert client.post(URL, json=report(patientName="राहुल शर्मा"), headers=AUTH).status_code == 200
    call = db.tables[Table.CALLS][0]
    task = db.tables[Table.FOLLOW_UP_TASKS][0]
    assert call["caller_name"] == "Rahul Sharma" and call["patient_name"] == "Rahul Sharma"
    assert call["original_name"] == "राहुल शर्मा"
    assert task["caller_name"] == "Rahul Sharma" and task["original_name"] == "राहुल शर्मा"
    assert call["structured_analysis"]["patientName"] == "राहुल शर्मा"  # raw AI output is untouched


def test_latin_name_is_saved_as_is_without_an_original(client, db):
    client.post(URL, json=report(), headers=AUTH)
    call = db.tables[Table.CALLS][0]
    task = db.tables[Table.FOLLOW_UP_TASKS][0]
    assert call["caller_name"] == "participant_001" and call["original_name"] is None
    assert task["caller_name"] == "participant_001" and task["original_name"] is None


def test_redelivery_with_a_latin_name_clears_the_original(client, db):
    client.post(URL, json=report(patientName="मोहम्मद अजूद्दीन"), headers=AUTH)
    assert db.tables[Table.CALLS][0]["original_name"] == "मोहम्मद अजूद्दीन"
    client.post(URL, json=report(patientName="Mohammad Ajuddin"), headers=AUTH)
    call = db.tables[Table.CALLS][0]
    task = db.tables[Table.FOLLOW_UP_TASKS][0]
    assert call["caller_name"] == "Mohammad Ajuddin" and call["original_name"] is None
    assert task["caller_name"] == "Mohammad Ajuddin" and task["original_name"] is None


def test_devanagari_name_from_caller_id_is_converted_when_the_ai_found_no_name(client, db):
    body = report(patientName=None)
    body["message"]["call"]["customer"]["name"] = "सुनीता वर्मा"
    client.post(URL, json=body, headers=AUTH)
    call = db.tables[Table.CALLS][0]
    assert call["caller_name"] == "Sunita Varma" and call["original_name"] == "सुनीता वर्मा"
    assert call["patient_name"] is None
    assert db.tables[Table.FOLLOW_UP_TASKS][0]["original_name"] == "सुनीता वर्मा"


def test_minimal_storage_also_converts_the_name_the_caller_volunteered(client, db):
    client.post(URL, json=report(consent=ConsentStatus.DECLINED, patientName="प्रिया पटेल"), headers=AUTH)
    call = db.tables[Table.CALLS][0]
    assert call["caller_name"] == "Priya Patel" and call["patient_name"] == "Priya Patel"
    assert call["original_name"] == "प्रिया पटेल"
    assert db.tables[Table.FOLLOW_UP_TASKS] == []


def test_a_conversion_problem_never_loses_the_call(client, db, monkeypatch):
    def broken(*_args, **_kwargs):
        raise RuntimeError("library failure")

    monkeypatch.setattr("app.domain.names.transliterate", broken)
    assert client.post(URL, json=report(patientName="राहुल शर्मा"), headers=AUTH).status_code == 200
    call = db.tables[Table.CALLS][0]
    assert call["caller_name"] == "राहुल शर्मा" and call["original_name"] is None


def test_redelivery_keeps_staff_status_and_single_task(client, db):
    client.post(URL, json=report(), headers=AUTH)
    db.tables[Table.CALLS][0]["follow_up_status"] = FollowUpStatus.IN_PROGRESS
    db.tables[Table.FOLLOW_UP_TASKS][0]["status"] = FollowUpStatus.IN_PROGRESS
    client.post(URL, json=report(), headers=AUTH)
    assert len(db.tables[Table.CALLS]) == 1 and len(db.tables[Table.FOLLOW_UP_TASKS]) == 1
    assert db.tables[Table.CALLS][0]["follow_up_status"] == FollowUpStatus.IN_PROGRESS
    assert db.tables[Table.FOLLOW_UP_TASKS][0]["status"] == FollowUpStatus.IN_PROGRESS


def test_declined_minimal_storage_and_task_cleanup(client, db):
    client.post(URL, json=report(), headers=AUTH)
    assert db.tables[Table.FOLLOW_UP_TASKS]
    r = client.post(URL, json=report(consent=ConsentStatus.DECLINED), headers=AUTH)
    out = r.json()
    assert out["minimalStorage"] and out["taskCreated"] is False
    call = db.tables[Table.CALLS][0]
    assert call["consent_status"] == ConsentStatus.DECLINED
    assert call["summary"] is None and call["transcript"] is None and call["structured_analysis"] is None
    assert call["caller_phone"] == "+10000000001"
    assert db.tables[Table.FOLLOW_UP_TASKS] == []


def test_missing_structured_output_is_minimal(client, db):
    body = report()
    body["message"]["artifact"]["structuredOutputs"] = {}
    r = client.post(URL, json=body, headers=AUTH)
    assert r.json()["consentStatus"] == ConsentStatus.NOT_OBTAINED
    assert db.tables[Table.CALLS][0]["patient_name"] == "Not provided"


def test_no_follow_up_purpose(client, db):
    r = client.post(URL, json=report(purpose=CallPurpose.SPAM), headers=AUTH)
    assert r.json()["requiresFollowUp"] is False
    assert Table.FOLLOW_UP_TASKS not in db.tables or db.tables[Table.FOLLOW_UP_TASKS] == []
    assert db.tables[Table.CALLS][0]["follow_up_status"] == FollowUpStatus.NOT_APPLICABLE


def test_task_insert_failure_reports_saved_call(client, db):
    original = db.table

    def failing_table(name):
        query = original(name)
        if name == Table.FOLLOW_UP_TASKS:
            query.execute = lambda: (_ for _ in ()).throw(RuntimeError("boom"))
        return query

    db.table = failing_table
    r = client.post(URL, json=report(), headers=AUTH)
    assert r.status_code == 500
    assert r.json() == {"error": ErrorMessage.TASK_INSERT_FAILED, "callId": 1}


def test_malformed_report_payload_is_400(client):
    body = report()
    body["message"]["call"] = "not-an-object"
    assert client.post(URL, json=body, headers=AUTH).status_code == 400
