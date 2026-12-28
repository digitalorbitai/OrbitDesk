import pytest
from fastapi.testclient import TestClient

from app.api.routes.vapi_webhook import get_client_factory
from app.core.config import EnvVar
from app.core.error_messages import ErrorMessage
from app.core.constants import VAPI_STRUCTURED_OUTPUT_ID, VAPI_WEBHOOK_PATH
from app.domain.enums import (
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
    # No separate call priority anymore; only the task carries one.
    assert call["priority"] is None and call["follow_up_status"] == FollowUpStatus.NEW
    assert call["call_duration_seconds"] == 120 and call["transcript"] == "hello"
    task = db.tables[Table.FOLLOW_UP_TASKS][0]
    assert task["priority"] == TaskPriority.HIGH and task["status"] == TaskStatus.TO_DO
    assert "caller_phone" not in task


def test_emergency_task_is_urgent(client, db):
    r = client.post(URL, json=report(purpose=CallPurpose.EMERGENCY), headers=AUTH)
    assert r.status_code == 200
    task = db.tables[Table.FOLLOW_UP_TASKS][0]
    assert task["priority"] == TaskPriority.URGENT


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
    assert "caller_phone" not in call and call["patient_phone"] is None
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


def test_general_inquiry_answered_creates_no_task(client, db):
    r = client.post(
        URL,
        json=report(purpose=CallPurpose.GENERAL_INQUIRY, unansweredQuestion=""),
        headers=AUTH,
    )
    assert r.json()["requiresFollowUp"] is False
    assert Table.FOLLOW_UP_TASKS not in db.tables or db.tables[Table.FOLLOW_UP_TASKS] == []


def test_general_inquiry_unanswered_creates_task(client, db):
    r = client.post(
        URL,
        json=report(
            purpose=CallPurpose.GENERAL_INQUIRY,
            unansweredQuestion="Do you offer sedation?",
        ),
        headers=AUTH,
    )
    assert r.json()["requiresFollowUp"] is True
    task = db.tables[Table.FOLLOW_UP_TASKS][0]
    assert "Do you offer sedation?" in task["description"]
    assert task["priority"] == TaskPriority.LOW and task["due_at"] is None


def test_declined_ai_consent_with_callback_consent_creates_callback_task(client, db):
    r = client.post(
        URL,
        json=report(
            consent=ConsentStatus.DECLINED,
            purpose=CallPurpose.CALLBACK_REQUEST,
            callbackConsent="granted",
        ),
        headers=AUTH,
    )
    out = r.json()
    assert out["minimalStorage"] and out["requiresFollowUp"] and out["taskCreated"]
    call = db.tables[Table.CALLS][0]
    assert call["consent_status"] == ConsentStatus.DECLINED
    assert call["follow_up_status"] == FollowUpStatus.NEW
    assert call["call_purpose"] == CallPurpose.CALLBACK_REQUEST
    assert call["transcript"] is None
    assert call["structured_analysis"] == {"callbackConsent": "granted"}
    task = db.tables[Table.FOLLOW_UP_TASKS][0]
    assert task["caller_name"] == "participant_001"
    assert "caller_phone" not in task
    assert "explicitly agreed" in task["description"]


def test_declined_ai_callback_without_dictated_phone_uses_caller_id(client, db):
    r = client.post(
        URL,
        json=report(
            consent=ConsentStatus.DECLINED,
            purpose=CallPurpose.CALLBACK_REQUEST,
            callbackConsent="granted",
            patientPhone="",
        ),
        headers=AUTH,
    )
    out = r.json()
    assert out["minimalStorage"] and out["requiresFollowUp"] and out["taskCreated"]
    call = db.tables[Table.CALLS][0]
    assert call["patient_phone"] == "+10000000001"
    assert call["structured_analysis"] == {"callbackConsent": "granted"}
    task = db.tables[Table.FOLLOW_UP_TASKS][0]
    assert "caller_phone" not in task


def test_declined_ai_and_callback_consent_creates_no_task(client, db):
    r = client.post(
        URL,
        json=report(consent=ConsentStatus.DECLINED, callbackConsent="declined"),
        headers=AUTH,
    )
    out = r.json()
    assert out["minimalStorage"] and not out["requiresFollowUp"] and not out["taskCreated"]
    assert db.tables[Table.CALLS][0]["patient_phone"] is None
    assert Table.FOLLOW_UP_TASKS not in db.tables or db.tables[Table.FOLLOW_UP_TASKS] == []


@pytest.mark.parametrize(
    "purpose,extra",
    [
        (CallPurpose.APPOINTMENT_REQUEST, {}),
        (CallPurpose.RESCHEDULING, {"appointmentChangeType": "rescheduling"}),
        (CallPurpose.CANCELLATION, {"appointmentChangeType": "cancellation"}),
    ],
)
def test_same_calling_number_is_final_patient_phone(client, db, purpose, extra):
    body = report(purpose=purpose, patientPhone="+1 (000) 000-0001", **extra)
    assert client.post(URL, json=body, headers=AUTH).status_code == 200
    call = db.tables[Table.CALLS][0]
    assert call["patient_phone"] == "+10000000001"
    assert "caller_phone" not in call
    assert "caller_phone" not in db.tables[Table.FOLLOW_UP_TASKS][0]


def test_alternate_number_is_not_overwritten_by_caller_id(client, db):
    body = report(patientPhone="(416) 555-0199")
    assert client.post(URL, json=body, headers=AUTH).status_code == 200
    assert db.tables[Table.CALLS][0]["patient_phone"] == "+14165550199"


@pytest.mark.parametrize("structured_phone", ["", "123", "not-a-number"])
def test_empty_or_invalid_patient_phone_uses_vapi_safety_net(client, db, structured_phone):
    body = report(patientPhone=structured_phone)
    assert client.post(URL, json=body, headers=AUTH).status_code == 200
    assert db.tables[Table.CALLS][0]["patient_phone"] == "+10000000001"


def test_no_follow_up_does_not_retain_patient_phone(client, db):
    body = report(purpose=CallPurpose.GENERAL_INQUIRY, unansweredQuestion="")
    assert client.post(URL, json=body, headers=AUTH).status_code == 200
    assert db.tables[Table.CALLS][0]["patient_phone"] is None
