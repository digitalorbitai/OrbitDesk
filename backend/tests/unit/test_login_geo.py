from datetime import datetime, timedelta, timezone

import pytest

from app.core.errors import ApiError
from app.services import auth_service
from app.services.login_geo import RequestContext, evaluate_login_geo, extract_client_ip
from tests.fakes import FakeSupabase

NOW = datetime(2026, 12, 28, 15, 0, tzinfo=timezone.utc)
ONTARIO = {
    "country": {"iso_code": "CA", "names": {"en": "Canada"}},
    "subdivisions": [{"names": {"en": "Ontario"}}],
    "city": {"names": {"en": "Brampton"}},
}
QUEBEC = {
    "country": {"iso_code": "CA", "names": {"en": "Canada"}},
    "subdivisions": [{"names": {"en": "Quebec"}}],
    "city": {"names": {"en": "Montreal"}},
}
USA = {
    "country": {"iso_code": "US", "names": {"en": "United States"}},
    "subdivisions": [{"names": {"en": "New York"}}],
    "city": {"names": {"en": "Buffalo"}},
}
RECORDS = {"99.224.0.1": ONTARIO, "24.200.0.1": QUEBEC, "8.8.8.8": USA}


def lookup(ip):
    return RECORDS.get(ip)


def context(ip):
    return RequestContext(ip_address=ip, user_agent="test-browser")


def enable_ontario(monkeypatch):
    monkeypatch.setenv("LOGIN_GEO_MODE", "ontario")


def set_override(monkeypatch, scope="worldwide", until=None):
    monkeypatch.setenv("LOGIN_GEO_TRAVEL_OVERRIDE_EMAIL", "kabra.skit@gmail.com")
    monkeypatch.setenv("LOGIN_GEO_TRAVEL_OVERRIDE_SCOPE", scope)
    monkeypatch.setenv(
        "LOGIN_GEO_TRAVEL_OVERRIDE_UNTIL",
        (until or (NOW + timedelta(days=2))).isoformat(),
    )


def test_extract_client_ip_trusts_only_private_proxy_and_rightmost_forwarded():
    assert extract_client_ip("172.18.0.5", "1.1.1.1, 99.224.0.1") == "99.224.0.1"
    assert extract_client_ip("8.8.4.4", "99.224.0.1") == "8.8.4.4"
    assert extract_client_ip("172.18.0.5", "not-an-ip") == "172.18.0.5"
    assert extract_client_ip(None, "99.224.0.1") is None


@pytest.mark.parametrize(
    ("ip", "allowed", "reason"),
    [
        ("99.224.0.1", True, None),
        ("24.200.0.1", False, "outside_ontario"),
        ("8.8.8.8", False, "outside_canada"),
        ("203.0.113.10", False, "non_public_ip"),
        (None, False, "unknown_ip"),
    ],
)
def test_ontario_policy(monkeypatch, ip, allowed, reason):
    enable_ontario(monkeypatch)
    decision = evaluate_login_geo(context(ip), "staff@example.com", now=NOW, lookup=lookup)
    assert decision.allowed is allowed
    assert decision.metadata["blocked_reason"] == reason
    assert decision.metadata["user_agent"] == "test-browser"


def test_unknown_public_location_fails_closed(monkeypatch):
    enable_ontario(monkeypatch)
    decision = evaluate_login_geo(
        context("45.45.45.45"), "staff@example.com", now=NOW, lookup=lambda ip: None
    )
    assert not decision.allowed
    assert decision.metadata["blocked_reason"] == "unknown_location"


def test_missing_database_fails_closed(monkeypatch, tmp_path):
    enable_ontario(monkeypatch)
    monkeypatch.setenv("LOGIN_GEO_DB_PATH", str(tmp_path / "missing.mmdb"))
    decision = evaluate_login_geo(context("99.224.0.1"), "staff@example.com", now=NOW)
    assert not decision.allowed
    assert decision.metadata["blocked_reason"] == "geo_database_unavailable"


def test_mode_off_allows_without_database(monkeypatch, tmp_path):
    monkeypatch.setenv("LOGIN_GEO_MODE", "off")
    monkeypatch.setenv("LOGIN_GEO_DB_PATH", str(tmp_path / "missing.mmdb"))
    decision = evaluate_login_geo(context("8.8.8.8"), "staff@example.com", now=NOW)
    assert decision.allowed
    assert decision.metadata["geo_policy"] == "off"


@pytest.mark.parametrize(
    ("email", "ip", "scope", "until", "allowed"),
    [
        ("kabra.skit@gmail.com", "24.200.0.1", "canada", None, True),
        ("kabra.skit@gmail.com", "8.8.8.8", "canada", None, False),
        ("Kabra.skit@gmail.com", "8.8.8.8", "worldwide", None, True),
        ("staff@example.com", "8.8.8.8", "worldwide", None, False),
        (
            "kabra.skit@gmail.com",
            "8.8.8.8",
            "worldwide",
            NOW - timedelta(seconds=1),
            False,
        ),
    ],
)
def test_travel_override(monkeypatch, email, ip, scope, until, allowed):
    enable_ontario(monkeypatch)
    set_override(monkeypatch, scope=scope, until=until)
    decision = evaluate_login_geo(context(ip), email, now=NOW, lookup=lookup)
    assert decision.allowed is allowed
    assert decision.override_used is allowed


def fake_client(email="staff@example.com"):
    fake = FakeSupabase(
        {
            "token": {
                "id": "user-1",
                "email": email,
                "password": "correct",
                "refresh": "refresh-1",
            }
        }
    )
    fake.tables["profiles"] = [
        {
            "id": "user-1",
            "email": email,
            "full_name": "Staff",
            "role": "Front_Desk",
            "is_active": True,
        }
    ]
    return fake


def audit_rows(fake):
    return fake.tables.get("security_audit_logs", [])


def test_login_geo_block_happens_before_password_and_audits(monkeypatch):
    enable_ontario(monkeypatch)
    monkeypatch.setattr(
        "app.services.auth_service.evaluate_login_geo",
        lambda ctx, email: evaluate_login_geo(ctx, email, now=NOW, lookup=lookup),
    )
    monkeypatch.setattr("app.services.audit_service.get_service_client", lambda: fake)
    fake = fake_client()
    calls = []
    original = fake.auth.sign_in_with_password
    fake.auth.sign_in_with_password = lambda creds: calls.append(creds) or original(creds)

    with pytest.raises(ApiError) as exc:
        auth_service.login(fake, "staff@example.com", "correct", context("8.8.8.8"))

    assert exc.value.status == 401
    assert calls == []
    row = audit_rows(fake)[0]
    assert row["event_type"] == "login_failed"
    assert row["metadata"]["ip_address"] == "8.8.8.8"
    assert row["metadata"]["country_code"] == "US"
    assert row["metadata"]["blocked_reason"] == "outside_canada"
    assert "password" not in row["metadata"]


def test_login_success_audits_geo_metadata(monkeypatch):
    enable_ontario(monkeypatch)
    monkeypatch.setattr(
        "app.services.auth_service.evaluate_login_geo",
        lambda ctx, email: evaluate_login_geo(ctx, email, now=NOW, lookup=lookup),
    )
    fake = fake_client()
    monkeypatch.setattr("app.services.audit_service.get_service_client", lambda: fake)
    monkeypatch.setattr("app.services.auth_service.get_service_client", lambda: fake)

    session = auth_service.login(fake, "staff@example.com", "correct", context("99.224.0.1"))

    assert session.access_token == "token"
    row = audit_rows(fake)[0]
    assert row["event_type"] == "login_succeeded"
    assert row["metadata"]["province"] == "Ontario"
    assert row["metadata"]["city"] == "Brampton"
    assert row["metadata"]["geo_allowed"] is True


def test_refresh_outside_ontario_blocked_without_override(monkeypatch):
    enable_ontario(monkeypatch)
    monkeypatch.setattr(
        "app.services.auth_service.evaluate_login_geo",
        lambda ctx, email: evaluate_login_geo(ctx, email, now=NOW, lookup=lookup),
    )
    fake = fake_client()
    monkeypatch.setattr("app.services.audit_service.get_service_client", lambda: fake)
    calls = []
    original = fake.auth.refresh_session
    fake.auth.refresh_session = lambda token: calls.append(token) or original(token)

    with pytest.raises(ApiError):
        auth_service.refresh(fake, "refresh-1", context("24.200.0.1"))

    assert calls == []
    assert audit_rows(fake)[0]["metadata"]["auth_action"] == "refresh"
    assert audit_rows(fake)[0]["metadata"]["blocked_reason"] == "outside_ontario"


def test_refresh_travel_override_only_for_configured_email(monkeypatch):
    enable_ontario(monkeypatch)
    set_override(monkeypatch, scope="worldwide")
    monkeypatch.setattr(
        "app.services.auth_service.evaluate_login_geo",
        lambda ctx, email: evaluate_login_geo(ctx, email, now=NOW, lookup=lookup),
    )

    saket = fake_client("kabra.skit@gmail.com")
    monkeypatch.setattr("app.services.audit_service.get_service_client", lambda: saket)
    session = auth_service.refresh(saket, "refresh-1", context("8.8.8.8"))
    assert session.access_token == "token"
    assert audit_rows(saket)[0]["metadata"]["override_used"] is True

    staff = fake_client("staff@example.com")
    monkeypatch.setattr("app.services.audit_service.get_service_client", lambda: staff)
    with pytest.raises(ApiError):
        auth_service.refresh(staff, "refresh-1", context("8.8.8.8"))
    assert staff.auth.signed_out
    assert audit_rows(staff)[0]["metadata"]["failure_reason"] == "geo_blocked"
