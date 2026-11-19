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
from app.repositories.call_repository import Table

SECRET = "test-secret"
OUTPUT_ID = VAPI_STRUCTURED_OUTPUT_ID
URL = VAPI_WEBHOOK_PATH


class Resp:
    def __init__(self, data):
        self.data = data


class FakeQuery:
    def __init__(self, db, table):
        self.db, self.table = db, table
        self.op = None
        self.payload = None
        self.filters = {}
        self.opts = {}

    def select(self, *_a):
        self.op = "select"
        return self

    def upsert(self, payload, **opts):
        self.op, self.payload, self.opts = "upsert", payload, opts
        return self

    def update(self, payload):
        self.op, self.payload = "update", payload
        return self

    def delete(self):
        self.op = "delete"
        return self

    def eq(self, col, val):
        self.filters[col] = val
        return self

    def limit(self, _n):
        return self

    def execute(self):
        db, t = self.db, self.table
        db.log.append((t, self.op, self.payload, dict(self.filters), self.opts))
        rows = db.tables.setdefault(t, [])
        if self.op == "select":
            return Resp([r for r in rows if all(r.get(k) == v for k, v in self.filters.items())])
        if self.op == "upsert":
            key = self.opts["on_conflict"]
            existing = next((r for r in rows if r.get(key) == self.payload.get(key)), None)
            if existing:
                if self.opts.get("ignore_duplicates"):
                    return Resp([])
                existing.update(self.payload)
                return Resp([existing])
            row = {"id": len(rows) + 1, **self.payload}
            rows.append(row)
            return Resp([row])
        if self.op == "update":
            hit = [r for r in rows if all(r.get(k) == v for k, v in self.filters.items())]
            for r in hit:
                r.update(self.payload)
            return Resp(hit)
        if self.op == "delete":
            db.tables[t] = [r for r in rows if not all(r.get(k) == v for k, v in self.filters.items())]
            return Resp([])


class FakeDB:
    def __init__(self):
        self.tables = {}
        self.log = []

    def table(self, name):
        return FakeQuery(self, name)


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
