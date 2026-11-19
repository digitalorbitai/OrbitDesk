from pathlib import Path

from streamlit.testing.v1 import AppTest

import data

APP = str(Path(__file__).resolve().parents[1] / "app.py")

CALLS = [
    {"id": 1, "consent_status": "granted", "created_at": "2026-03-01T10:00:00+00:00",
     "patient_name": "participant_001", "patient_phone": "+10000000000", "call_purpose": "appointment_request",
     "requires_follow_up": True, "priority": "high", "summary": "Patient looking to book.",
     "call_duration_seconds": 120},
    {"id": 2, "consent_status": "declined", "created_at": "2026-03-01T11:00:00+00:00",
     "caller_phone": "+10000000001", "call_duration_seconds": 30},
]
TASKS = [{"id": 1, "call_id": 1, "status": "To-Do", "priority": "High", "description": "Call them",
          "created_at": "2026-03-01T10:05:00+00:00"}]


def test_login_screen_renders_when_signed_out():
    at = AppTest.from_file(APP).run(timeout=30)
    assert not at.exception
    assert any("Dental Receptionist" in t.value for t in at.title)
    assert len(at.text_input) == 2


def test_dashboard_renders_when_signed_in(monkeypatch):
    monkeypatch.setattr(data, "load_calls_and_tasks", lambda *_a: (CALLS, TASKS))
    at = AppTest.from_file(APP)
    at.session_state["client"] = object()
    at.session_state["profile"] = {"full_name": "Test User", "role": "staff"}
    at.session_state["practice"] = "Test Dental"
    at.run(timeout=30)
    assert not at.exception
    metrics = {m.label: m.value for m in at.metric}
    assert metrics["Total calls"] == "2"
    assert metrics["Active tasks"] == "1"
    assert metrics["Total call minutes"] == "2.5"
