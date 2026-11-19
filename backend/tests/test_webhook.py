import pytest
from fastapi.testclient import TestClient

from app import settings
from app.main import app
from app.webhook import get_db_factory

SECRET = "test-secret"
OUTPUT_ID = settings.STRUCTURED_OUTPUT_ID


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
    monkeypatch.setenv("VAPI_WEBHOOK_SECRET", SECRET)
    app.dependency_overrides[get_db_factory] = lambda: (lambda: db)
    yield TestClient(app)
    app.dependency_overrides.clear()


def report(consent="granted", purpose="appointment_request", **extra):
    result = {
        "consentStatus": consent, "callPurpose": purpose, "patientName": "participant_001",
        "patientPhone": "+10000000000", "patientType": "new_patient",
        "serviceRequested": "Cleaning", "preferredAppointmentDateTime": "2026-03-02T09:00:00Z",
        **extra,
    }
    return {
        "message": {
            "type": "end-of-call-report",
            "startedAt": "2026-03-01T10:00:00Z", "endedAt": "2026-03-01T10:02:00Z",
            "call": {"id": "call_001", "customer": {"number": "+10000000001"}},
            "artifact": {"transcript": "hello", "structuredOutputs": {OUTPUT_ID: {"result": result}}},
        }
    }


AUTH = {"Authorization": f"Bearer {SECRET}"}


def test_unauthorized(client):
    assert client.post("/api/vapi/webhook", json=report()).status_code == 401
    assert client.post("/api/vapi/webhook", json=report(), headers={"Authorization": "Bearer nope"}).status_code == 401


def test_no_secret_configured_rejects(client, monkeypatch):
    monkeypatch.delenv("VAPI_WEBHOOK_SECRET")
    assert client.post("/api/vapi/webhook", json=report(), headers=AUTH).status_code == 401


def test_ignores_other_message_types(client):
    r = client.post("/api/vapi/webhook", json={"message": {"type": "status-update"}}, headers=AUTH)
    assert r.json() == {"received": True, "ignored": True}


def test_missing_call_id(client):
    body = report()
    del body["message"]["call"]["id"]
    assert client.post("/api/vapi/webhook", json=body, headers=AUTH).status_code == 400


def test_granted_creates_call_and_task(client, db):
    r = client.post("/api/vapi/webhook", json=report(), headers=AUTH)
    assert r.status_code == 200
    out = r.json()
    assert out["success"] and out["requiresFollowUp"] and not out["minimalStorage"]
    call = db.tables["calls"][0]
    assert call["priority"] == "high" and call["follow_up_status"] == "New"
    assert call["call_duration_seconds"] == 120 and call["transcript"] == "hello"
    task = db.tables["follow_up_tasks"][0]
    assert task["priority"] == "High" and task["status"] == "To-Do"
    assert task["caller_phone"] == "+10000000000"


def test_redelivery_keeps_staff_status_and_single_task(client, db):
    client.post("/api/vapi/webhook", json=report(), headers=AUTH)
    db.tables["calls"][0]["follow_up_status"] = "In Progress"
    db.tables["follow_up_tasks"][0]["status"] = "In Progress"
    client.post("/api/vapi/webhook", json=report(), headers=AUTH)
    assert len(db.tables["calls"]) == 1 and len(db.tables["follow_up_tasks"]) == 1
    assert db.tables["calls"][0]["follow_up_status"] == "In Progress"
    assert db.tables["follow_up_tasks"][0]["status"] == "In Progress"


def test_declined_minimal_storage_and_task_cleanup(client, db):
    client.post("/api/vapi/webhook", json=report(), headers=AUTH)
    assert db.tables["follow_up_tasks"]
    r = client.post("/api/vapi/webhook", json=report(consent="declined"), headers=AUTH)
    out = r.json()
    assert out["minimalStorage"] and out["taskCreated"] is False
    call = db.tables["calls"][0]
    assert call["consent_status"] == "declined"
    assert call["summary"] is None and call["transcript"] is None and call["structured_analysis"] is None
    assert call["caller_phone"] == "+10000000001"
    assert db.tables["follow_up_tasks"] == []


def test_missing_structured_output_is_minimal(client, db):
    body = report()
    body["message"]["artifact"]["structuredOutputs"] = {}
    r = client.post("/api/vapi/webhook", json=body, headers=AUTH)
    assert r.json()["consentStatus"] == "not_obtained"
    assert db.tables["calls"][0]["patient_name"] == "Not provided"


def test_no_follow_up_purpose(client, db):
    r = client.post("/api/vapi/webhook", json=report(purpose="spam"), headers=AUTH)
    assert r.json()["requiresFollowUp"] is False
    assert "follow_up_tasks" not in db.tables or db.tables["follow_up_tasks"] == []
    assert db.tables["calls"][0]["follow_up_status"] == "Not applicable"
