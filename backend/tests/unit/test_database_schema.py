from types import SimpleNamespace

import pytest

from app.core import database
from app.core.config import Settings


def _settings(schema="orbitdesk"):
    return Settings(
        supabase_url="https://example.supabase.co",
        supabase_publishable_key="publishable",
        supabase_secret_key="sb_secret_test",
        supabase_schema=schema,
        vapi_webhook_secret=None,
        cors_allowed_origins=("http://localhost:3000",),
    )


def test_service_and_user_clients_are_pinned_to_orbitdesk_schema(monkeypatch):
    calls = []

    def fake_create_client(url, key, options=None):
        calls.append((url, key, options))
        return SimpleNamespace(postgrest=SimpleNamespace(auth=lambda token: None))

    monkeypatch.setattr(database, "create_client", fake_create_client)
    monkeypatch.setattr(database, "get_settings", lambda: _settings())
    database.get_service_client.cache_clear()
    try:
        database.get_service_client()
        database.create_user_client("user-token")
    finally:
        database.get_service_client.cache_clear()

    assert [call[2].schema for call in calls] == ["orbitdesk", "orbitdesk"]


def test_public_schema_is_refused(monkeypatch):
    monkeypatch.setattr(database, "get_settings", lambda: _settings("public"))
    database.get_service_client.cache_clear()
    try:
        with pytest.raises(database.ConfigurationError):
            database.get_service_client()
        with pytest.raises(database.ConfigurationError):
            database.create_user_client("user-token")
    finally:
        database.get_service_client.cache_clear()
