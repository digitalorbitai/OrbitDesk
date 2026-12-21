from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app.api.dependencies import get_user_client_factory
from app.core.error_messages import ErrorMessage
from app.domain.enums import ConsentStatus, FollowUpStatus, TaskStatus
from app.main import app
from app.repositories.common import Table
from tests.fakes import FakeSupabase

TOKEN = "token_staff_001"
HEADERS = {"Authorization": f"Bearer {TOKEN}"}
ADMIN_TOKEN = "token_admin_001"
ADMIN_HEADERS = {"Authorization": f"Bearer {ADMIN_TOKEN}"}
NOW = datetime.now(timezone.utc)


def iso(hours_ago: float) -> str:
    return (NOW - timedelta(hours=hours_ago)).isoformat()


@pytest.fixture
def db():
    fake = FakeSupabase({
        TOKEN: {"id": "user_001", "email": "staff_001@example.com", "password": "pw_001", "refresh": "refresh_001"},
        "token_nostaff": {"id": "user_002", "email": "nostaff@example.com", "password": "pw_002", "refresh": "refresh_002"},
        ADMIN_TOKEN: {"id": "user_003", "email": "admin_001@example.com", "password": "pw_003", "refresh": "refresh_003"},
    })
    fake.tables[Table.PROFILES] = [
        {"id": "user_001", "full_name": "Staff One", "role": "Front_Desk"},
        {"id": "user_003", "full_name": "Admin One", "role": "Office_Admin"},
    ]
    fake.tables[Table.OFFICE_SETTINGS] = [{"practice_name": "Test Dental"}]
    fake.tables[Table.CALLS] = [
        {"id": 1, "created_at": iso(1), "consent_status": ConsentStatus.GRANTED, "follow_up_status": "New", "call_purpose": "billing",
         "caller_name": "Rahul Sharma", "original_name": "राहुल शर्मा"},
        {"id": 2, "created_at": iso(2), "consent_status": ConsentStatus.DECLINED, "follow_up_status": "Not applicable"},
        {"id": 3, "created_at": iso(30), "consent_status": ConsentStatus.GRANTED, "follow_up_status": "New"},
        {"id": 4, "created_at": iso(100), "consent_status": ConsentStatus.GRANTED, "follow_up_status": "New"},
    ]
    task = {"priority": "Normal", "status": "To-Do", "created_at": iso(1), "updated_at": iso(1), "title": "t"}
    fake.tables[Table.FOLLOW_UP_TASKS] = [
        {"id": 10, "call_id": 1, **task, "due_at": iso(5), "caller_name": "Rahul Sharma", "original_name": "राहुल शर्मा"},
        {"id": 11, "call_id": 2, **task, "due_at": iso(-5)},  # declined call: must never be listed
        {"id": 12, "call_id": 3, **task, "due_at": iso(-5), "status": "In Progress", "updated_by": "user_001", "updated_by_name": "Staff One"},
    ]
    fake.tables[Table.TASK_STATUS_HISTORY] = [
        {"id": 1, "task_id": 12, "from_status": "To-Do", "to_status": "In Progress",
         "changed_by": "user_001", "changed_by_name": "Staff One", "changed_at": iso(5)},
        {"id": 2, "task_id": 12, "from_status": "In Progress", "to_status": "Complete",
         "changed_by": "user_001", "changed_by_name": "Staff One", "changed_at": iso(4)},
        {"id": 3, "task_id": 12, "from_status": "Complete", "to_status": "In Progress",
         "changed_by": None, "changed_by_name": None, "changed_at": iso(3)},
    ]
    return fake


@pytest.fixture
def client(db):
    app.dependency_overrides[get_user_client_factory] = lambda: (lambda token=None: db)
    yield TestClient(app)
    app.dependency_overrides.clear()


# -------------------------------------------------------------------- auth --

def test_login_success_returns_tokens_and_profile(client):
    r = client.post("/api/v1/auth/login", json={"email": "staff_001@example.com", "password": "pw_001"})
    assert r.status_code == 200
    body = r.json()
    assert body["access_token"] == TOKEN and body["refresh_token"] == "refresh_001"
    assert body["profile"]["full_name"] == "Staff One"
    assert body["profile"]["role"] == "Front_Desk"
    assert body["profile"]["must_change_password"] is False


def test_login_wrong_password_is_generic_401(client):
    r = client.post("/api/v1/auth/login", json={"email": "staff_001@example.com", "password": "nope"})
    assert r.status_code == 401 and r.json() == {"error": ErrorMessage.LOGIN_FAILED}


def test_login_without_staff_profile_is_403_and_signs_out(client, db):
    r = client.post("/api/v1/auth/login", json={"email": "nostaff@example.com", "password": "pw_002"})
    assert r.status_code == 403 and r.json() == {"error": ErrorMessage.NO_STAFF_PROFILE}
    assert db.auth.signed_out


def test_login_returns_calls_since_last_login_and_stamps_it(client, db, monkeypatch):
    monkeypatch.setattr("app.services.auth_service.get_service_client", lambda: db)
    db.tables[Table.PROFILES][0]["last_login_at"] = iso(3)
    r = client.post("/api/v1/auth/login", json={"email": "staff_001@example.com", "password": "pw_001"})
    assert r.status_code == 200
    body = r.json()
    assert body["previous_last_login_at"] == iso(3)
    assert body["calls_since_last_login"] == 2  # calls 1 and 2 landed after that
    stamped = db.tables[Table.PROFILES][0]["last_login_at"]
    assert stamped and stamped > iso(3)


def test_login_without_previous_login_reports_zero_and_stamps(client, db, monkeypatch):
    monkeypatch.setattr("app.services.auth_service.get_service_client", lambda: db)
    r = client.post("/api/v1/auth/login", json={"email": "staff_001@example.com", "password": "pw_001"})
    assert r.status_code == 200
    body = r.json()
    assert body["previous_last_login_at"] is None
    assert body["calls_since_last_login"] == 0
    assert db.tables[Table.PROFILES][0]["last_login_at"]


def test_refresh_does_not_touch_last_login_at(client, db, monkeypatch):
    monkeypatch.setattr("app.services.auth_service.get_service_client", lambda: db)
    db.tables[Table.PROFILES][0]["last_login_at"] = iso(3)
    r = client.post("/api/v1/auth/refresh", json={"refresh_token": "refresh_001"})
    assert r.status_code == 200
    body = r.json()
    assert body["previous_last_login_at"] is None
    assert body["calls_since_last_login"] == 0
    assert db.tables[Table.PROFILES][0]["last_login_at"] == iso(3)


def test_login_still_succeeds_when_the_stamp_fails(client, db, monkeypatch):
    def boom():
        raise RuntimeError("no service key")

    monkeypatch.setattr("app.services.auth_service.get_service_client", boom)
    db.tables[Table.PROFILES][0]["last_login_at"] = iso(3)
    r = client.post("/api/v1/auth/login", json={"email": "staff_001@example.com", "password": "pw_001"})
    assert r.status_code == 200
    assert r.json()["calls_since_last_login"] == 2
    assert db.tables[Table.PROFILES][0]["last_login_at"] == iso(3)


def test_refresh(client):
    assert client.post("/api/v1/auth/refresh", json={"refresh_token": "refresh_001"}).status_code == 200
    r = client.post("/api/v1/auth/refresh", json={"refresh_token": "bad"})
    assert r.status_code == 401 and r.json() == {"error": ErrorMessage.SESSION_INVALID}


def test_me_and_logout(client, db):
    assert client.get("/api/v1/auth/me", headers=HEADERS).json()["full_name"] == "Staff One"
    assert client.post("/api/v1/auth/logout", headers=HEADERS).status_code == 204
    assert db.auth.signed_out


@pytest.mark.parametrize(
    "path",
    [
        "/api/v1/auth/me",
        "/api/v1/calls",
        "/api/v1/follow-up-tasks",
        "/api/v1/follow-up-tasks/history",
        "/api/v1/follow-up-tasks/overdue",
        "/api/v1/follow-up-tasks/10/history",
        "/api/v1/office-settings",
    ],
)
def test_protected_endpoints_need_a_token(client, path):
    r = client.get(path)
    assert r.status_code == 401 and r.json() == {"error": ErrorMessage.NOT_AUTHENTICATED}
    bad = client.get(path, headers={"Authorization": "Bearer garbage"})
    assert bad.status_code == 401 and bad.json() == {"error": ErrorMessage.SESSION_INVALID}


def test_valid_user_without_staff_profile_is_403(client):
    r = client.get("/api/v1/calls", headers={"Authorization": "Bearer token_nostaff"})
    assert r.status_code == 403


# ---------------------------------------------------------------- settings --

def test_office_settings_and_default(client, db):
    assert client.get("/api/v1/office-settings", headers=HEADERS).json() == {"practice_name": "Test Dental"}
    db.tables[Table.OFFICE_SETTINGS] = []
    assert client.get("/api/v1/office-settings", headers=HEADERS).json() == {"practice_name": "Dental Office"}


# ------------------------------------------------------------------- calls --

def test_calls_default_period_is_last_24_hours_newest_first(client):
    ids = [c["id"] for c in client.get("/api/v1/calls", headers=HEADERS).json()]
    assert ids == [1, 2]


def test_calls_week_and_custom_periods(client):
    assert [c["id"] for c in client.get("/api/v1/calls?period=week", headers=HEADERS).json()] == [1, 2, 3, 4]
    start = (NOW - timedelta(days=2)).date().isoformat()
    end = NOW.date().isoformat()
    ids = [c["id"] for c in client.get(f"/api/v1/calls?period=custom&start_date={start}&end_date={end}", headers=HEADERS).json()]
    assert 4 not in ids and 1 in ids


def test_calls_expose_the_original_name_only_when_it_was_converted(client):
    calls = {c["id"]: c for c in client.get("/api/v1/calls", headers=HEADERS).json()}
    assert calls[1]["caller_name"] == "Rahul Sharma" and calls[1]["original_name"] == "राहुल शर्मा"
    assert calls[2]["original_name"] is None


def test_custom_period_validation(client):
    r = client.get("/api/v1/calls?period=custom", headers=HEADERS)
    assert r.status_code == 400 and r.json() == {"error": ErrorMessage.CUSTOM_PERIOD_REQUIRED}
    r = client.get("/api/v1/calls?period=custom&start_date=2026-03-05&end_date=2026-03-01", headers=HEADERS)
    assert r.status_code == 400 and r.json() == {"error": ErrorMessage.INVALID_DATE_RANGE}
    assert client.get("/api/v1/calls?period=bogus", headers=HEADERS).status_code == 422


# ------------------------------------------------------------------- tasks --

def test_tasks_only_for_granted_calls_in_period(client):
    ids = [t["id"] for t in client.get("/api/v1/follow-up-tasks", headers=HEADERS).json()]
    assert ids == [10]  # call 2 declined; call 3 is outside the 24h period
    ids = [t["id"] for t in client.get("/api/v1/follow-up-tasks?period=week", headers=HEADERS).json()]
    assert sorted(ids) == [10, 12]


def test_tasks_expose_the_original_name_only_when_it_was_converted(client):
    tasks = {t["id"]: t for t in client.get("/api/v1/follow-up-tasks?period=week", headers=HEADERS).json()}
    assert tasks[10]["caller_name"] == "Rahul Sharma" and tasks[10]["original_name"] == "राहुल शर्मा"
    assert tasks[12]["original_name"] is None


def test_tasks_expose_who_last_modified_them(client):
    tasks = {t["id"]: t for t in client.get("/api/v1/follow-up-tasks?period=week", headers=HEADERS).json()}
    # Never changed by staff: the fields are present but empty.
    assert tasks[10]["updated_by"] is None and tasks[10]["updated_by_name"] is None
    assert tasks[12]["updated_by"] == "user_001" and tasks[12]["updated_by_name"] == "Staff One"


def test_task_history_lists_changes_newest_first_with_actor(client):
    r = client.get("/api/v1/follow-up-tasks/12/history", headers=HEADERS)
    assert r.status_code == 200
    entries = r.json()
    assert [e["id"] for e in entries] == [3, 2, 1]
    assert entries[1] == {
        "id": 2, "task_id": 12, "from_status": "In Progress", "to_status": "Complete",
        "changed_by": "user_001", "changed_by_name": "Staff One", "changed_at": entries[1]["changed_at"],
    }
    # A change that was not made by a signed-in staff member has no actor.
    assert entries[0]["changed_by"] is None and entries[0]["changed_by_name"] is None


def test_task_history_is_empty_when_status_never_changed(client):
    r = client.get("/api/v1/follow-up-tasks/10/history", headers=HEADERS)
    assert r.status_code == 200 and r.json() == []


def test_history_in_period_covers_all_tasks_newest_first(client):
    r = client.get("/api/v1/follow-up-tasks/history", headers=ADMIN_HEADERS)
    assert r.status_code == 200
    assert [e["id"] for e in r.json()] == [3, 2, 1]
    start = (NOW - timedelta(days=10)).date().isoformat()
    end = (NOW - timedelta(days=9)).date().isoformat()
    r = client.get(
        f"/api/v1/follow-up-tasks/history?period=custom&start_date={start}&end_date={end}",
        headers=ADMIN_HEADERS,
    )
    assert r.status_code == 200 and r.json() == []


def test_overdue_tasks_are_open_and_past_due_as_of_now(client):
    tasks = client.get("/api/v1/follow-up-tasks/overdue", headers=ADMIN_HEADERS).json()
    # 10 is due 5 hours ago and open; 12 is due in the future; 11 is not due yet.
    assert [t["id"] for t in tasks] == [10]


@pytest.mark.parametrize(
    "path", ["/api/v1/follow-up-tasks/history", "/api/v1/follow-up-tasks/overdue"]
)
def test_office_admin_views_are_refused_to_front_desk_staff(client, path):
    r = client.get(path, headers=HEADERS)
    assert r.status_code == 403 and r.json() == {"error": ErrorMessage.OFFICE_ADMIN_REQUIRED}
    assert client.get(path, headers=ADMIN_HEADERS).status_code == 200


def test_front_desk_staff_can_still_read_one_tasks_history(client):
    # The call-details popup shows a single task's history to every staff member.
    assert client.get("/api/v1/follow-up-tasks/12/history", headers=HEADERS).status_code == 200


def test_task_history_unknown_task_is_404(client):
    r = client.get("/api/v1/follow-up-tasks/999/history", headers=HEADERS)
    assert r.status_code == 404 and r.json() == {"error": ErrorMessage.TASK_NOT_FOUND}


def test_complete_task_resolves_call(client, db):
    r = client.patch("/api/v1/follow-up-tasks/10/status", json={"status": TaskStatus.COMPLETE}, headers=HEADERS)
    assert r.status_code == 200 and r.json()["status"] == TaskStatus.COMPLETE
    assert r.json()["completed_at"]
    call = next(c for c in db.tables[Table.CALLS] if c["id"] == 1)
    assert call["follow_up_status"] == FollowUpStatus.RESOLVED


def test_reopening_clears_completion_and_mirrors_status(client, db):
    client.patch("/api/v1/follow-up-tasks/10/status", json={"status": TaskStatus.COMPLETE}, headers=HEADERS)
    r = client.patch("/api/v1/follow-up-tasks/10/status", json={"status": TaskStatus.IN_PROGRESS}, headers=HEADERS)
    assert r.json()["completed_at"] is None
    call = next(c for c in db.tables[Table.CALLS] if c["id"] == 1)
    assert call["follow_up_status"] == FollowUpStatus.IN_PROGRESS


def test_status_update_errors(client):
    assert client.patch("/api/v1/follow-up-tasks/999/status", json={"status": TaskStatus.COMPLETE}, headers=HEADERS).status_code == 404
    assert client.patch("/api/v1/follow-up-tasks/10/status", json={"status": "Bogus"}, headers=HEADERS).status_code == 422
    assert client.patch("/api/v1/follow-up-tasks/10/status", json={"status": TaskStatus.COMPLETE}).status_code == 401


# -------------------------------------------------------------------- docs --

def test_openapi_documents_every_operation():
    spec = app.openapi()
    for path, operations in spec["paths"].items():
        for method, op in operations.items():
            assert op.get("summary") and op.get("description"), f"{method} {path} lacks docs"
