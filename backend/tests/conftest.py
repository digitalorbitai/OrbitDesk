import pytest


@pytest.fixture(autouse=True)
def login_geo_off_by_default(monkeypatch):
    """Production defaults to Ontario-only; the general test suite is local."""
    monkeypatch.setenv("LOGIN_GEO_MODE", "off")
    monkeypatch.delenv("LOGIN_GEO_TRAVEL_OVERRIDE_EMAIL", raising=False)
    monkeypatch.delenv("LOGIN_GEO_TRAVEL_OVERRIDE_UNTIL", raising=False)
    monkeypatch.delenv("LOGIN_GEO_TRAVEL_OVERRIDE_SCOPE", raising=False)
