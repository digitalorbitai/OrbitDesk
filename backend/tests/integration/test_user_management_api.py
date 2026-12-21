from __future__ import annotations

import uuid

import pytest
from fastapi.testclient import TestClient

from app.api.dependencies import get_service_client_dependency, get_user_client_factory
from app.core.error_messages import ErrorMessage
from app.main import app
from app.repositories.common import Table
from tests.fakes import FakeSupabase

ADMIN_ID = str(uuid.uuid4())
FRONT_ID = str(uuid.uuid4())
SUPER_ID = str(uuid.uuid4())
ADMIN_HEADERS = {"Authorization": "Bearer " + "admin_token"}
FRONT_HEADERS = {"Authorization": "Bearer " + "front_token"}
SUPER_HEADERS = {"Authorization": "Bearer " + "super_token"}


@pytest.fixture
def db():
    fake = FakeSupabase({
        "admin_token": {"id": ADMIN_ID, "email": "admin@example.com", "password": "AdminPass1!", "refresh": "r1"},
        "front_token": {"id": FRONT_ID, "email": "front@example.com", "password": "FrontPass1!", "refresh": "r2"},
        "super_token": {"id": SUPER_ID, "email": "super@example.com", "password": "SuperPass1!", "refresh": "r3"},
    })
    fake.tables[Table.PROFILES] = [
        {"id": ADMIN_ID, "email": "admin@example.com", "full_name": "Clinic Admin", "role": "Office_Admin", "is_active": True, "must_change_password": False, "is_internal_super_admin": False},
        {"id": FRONT_ID, "email": "front@example.com", "full_name": "Front Desk", "role": "Front_Desk", "is_active": True, "must_change_password": True, "is_internal_super_admin": False},
        {"id": SUPER_ID, "email": "super@example.com", "full_name": "Internal", "role": None, "is_active": True, "must_change_password": False, "is_internal_super_admin": True},
    ]
    fake.tables[Table.SECURITY_AUDIT_LOGS] = []
    return fake


@pytest.fixture
def client(db, monkeypatch):
    monkeypatch.setattr("app.services.auth_service.get_service_client", lambda: db)
    monkeypatch.setattr("app.services.audit_service.get_service_client", lambda: db)
    app.dependency_overrides[get_user_client_factory] = lambda: (lambda token=None: db)
    app.dependency_overrides[get_service_client_dependency] = lambda: db
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_admin_lists_only_clinic_users(client):
    r = client.get("/api/v1/users", headers=ADMIN_HEADERS)
    assert r.status_code == 200
    assert {u["email"] for u in r.json()} == {"admin@example.com", "front@example.com"}


def test_front_desk_cannot_manage_users_or_audit_logs(client):
    assert client.get("/api/v1/users", headers=FRONT_HEADERS).status_code == 403
    assert client.get("/api/v1/users/audit-logs", headers=FRONT_HEADERS).status_code == 403
    assert client.get("/api/v1/users/audit-logs", headers=ADMIN_HEADERS).status_code == 403


def test_admin_creates_user_with_generated_temporary_password(client, db):
    r = client.post("/api/v1/users", headers=ADMIN_HEADERS, json={
        "email": "New.User@Example.com", "full_name": "New User", "role": "Front_Desk",
        "password": "AdminChosen1!",
    })
    assert r.status_code == 201
    body = r.json()
    assert body["user"]["email"] == "new.user@example.com"
    assert body["user"]["must_change_password"] is True
    assert body["temporary_password"] != "AdminChosen1!"
    assert len(body["temporary_password"]) == 16
    events = [row["event_type"] for row in db.tables[Table.SECURITY_AUDIT_LOGS]]
    assert "user_created" in events and "temporary_password_issued" in events


def test_admin_cannot_modify_super_admin(client):
    r = client.patch(f"/api/v1/users/{SUPER_ID}", headers=ADMIN_HEADERS, json={"is_active": False})
    assert r.status_code == 404
    r = client.post(f"/api/v1/users/{SUPER_ID}/temporary-password", headers=ADMIN_HEADERS)
    assert r.status_code == 404


def test_admin_updates_role_and_active_status(client, db):
    r = client.patch(f"/api/v1/users/{FRONT_ID}", headers=ADMIN_HEADERS, json={"role": "Office_Admin"})
    assert r.status_code == 200 and r.json()["role"] == "Office_Admin"
    r = client.patch(f"/api/v1/users/{FRONT_ID}", headers=ADMIN_HEADERS, json={"is_active": False})
    assert r.status_code == 200 and r.json()["is_active"] is False
    assert db.tables[Table.SECURITY_AUDIT_LOGS][-1]["event_type"] == "user_inactivated"


def test_last_admin_and_self_deactivation_are_blocked(client):
    r = client.patch(f"/api/v1/users/{ADMIN_ID}", headers=ADMIN_HEADERS, json={"role": "Front_Desk"})
    assert r.status_code == 422 and r.json()["error"] == ErrorMessage.LAST_ADMIN_REQUIRED
    r = client.patch(f"/api/v1/users/{ADMIN_ID}", headers=ADMIN_HEADERS, json={"is_active": False})
    assert r.status_code == 422 and r.json()["error"] == ErrorMessage.SELF_DEACTIVATION_FORBIDDEN


def test_temporary_password_issue_forces_change(client, db):
    db.tables[Table.PROFILES][1]["must_change_password"] = False
    r = client.post(f"/api/v1/users/{FRONT_ID}/temporary-password", headers=ADMIN_HEADERS)
    assert r.status_code == 200
    assert r.json()["user"]["must_change_password"] is True
    assert len(r.json()["temporary_password"]) == 16


def test_inactive_user_cannot_login(client, db):
    db.tables[Table.PROFILES][1]["is_active"] = False
    r = client.post("/api/v1/auth/login", json={"email": "front@example.com", "password": "FrontPass1!"})
    assert r.status_code == 403 and r.json()["error"] == ErrorMessage.ACCOUNT_INACTIVE


def test_login_and_password_change_are_audited(client, db):
    r = client.post("/api/v1/auth/login", json={"email": "front@example.com", "password": "FrontPass1!"})
    assert r.status_code == 200 and r.json()["profile"]["must_change_password"] is True
    weak = client.post("/api/v1/auth/change-password", headers=FRONT_HEADERS, json={
        "current_password": "FrontPass1!", "new_password": "weak",
    })
    assert weak.status_code == 422
    changed = client.post("/api/v1/auth/change-password", headers=FRONT_HEADERS, json={
        "current_password": "FrontPass1!", "new_password": "StrongerPass2!",
    })
    assert changed.status_code == 204
    assert db.tables[Table.PROFILES][1]["must_change_password"] is False
    events = [row["event_type"] for row in db.tables[Table.SECURITY_AUDIT_LOGS]]
    assert "login_succeeded" in events and "password_changed" in events


def test_super_admin_can_read_audit_logs(client, db):
    db.tables[Table.SECURITY_AUDIT_LOGS].append({
        "id": str(uuid.uuid4()), "actor_id": ADMIN_ID, "actor_email": "admin@example.com",
        "event_type": "pdf_downloaded", "target_user_id": None,
        "metadata": {"call_id": 123}, "created_at": "2026-12-21T12:00:00+00:00",
    })
    r = client.get("/api/v1/users/audit-logs", headers=SUPER_HEADERS)
    assert r.status_code == 200
    assert r.json()[0]["event_type"] == "pdf_downloaded"


def test_user_can_change_password_anytime_from_profile(client, db):
    # Admin has must_change_password=False: this is the voluntary profile-page path.
    wrong = client.post("/api/v1/auth/change-password", headers=ADMIN_HEADERS, json={
        "current_password": "WrongPass1!", "new_password": "NewStrongPass2!",
    })
    assert wrong.status_code == 401

    same = client.post("/api/v1/auth/change-password", headers=ADMIN_HEADERS, json={
        "current_password": "AdminPass1!", "new_password": "AdminPass1!",
    })
    assert same.status_code == 422

    changed = client.post("/api/v1/auth/change-password", headers=ADMIN_HEADERS, json={
        "current_password": "AdminPass1!", "new_password": "NewStrongPass2!",
    })
    assert changed.status_code == 204
    assert db.tables[Table.PROFILES][0]["must_change_password"] is False
    events = [row["event_type"] for row in db.tables[Table.SECURITY_AUDIT_LOGS]]
    assert events[-1] == "password_changed"
