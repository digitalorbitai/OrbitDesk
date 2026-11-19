"""Supabase access for the dashboard.

Each browser session gets its own client signed in as that staff member, so
Supabase row-level security applies exactly as it did in the Next.js app.
Never share an authenticated client between sessions (no st.cache_resource).
"""

from __future__ import annotations

import os
from datetime import datetime
from typing import Any

from dotenv import load_dotenv
from supabase import Client, create_client

from dashboard_core import new_task_fields

load_dotenv()

CALL_LIMIT = 2000


def make_client() -> Client:
    url = os.environ.get("NEXT_PUBLIC_SUPABASE_URL")
    key = os.environ.get("NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY")
    if not url or not key:
        raise RuntimeError("Missing Supabase environment variables.")
    return create_client(url, key)


def sign_in(client: Client, email: str, password: str) -> dict | None:
    """Sign in and return the staff profile, or None if not authorised."""
    auth = client.auth.sign_in_with_password({"email": email, "password": password})
    user = auth.user
    if user is None:
        return None
    profile = (
        client.table("profiles")
        .select("full_name, role")
        .eq("id", user.id)
        .limit(1)
        .execute()
        .data
    )
    if not profile:
        client.auth.sign_out()
        return None
    return profile[0]


def load_practice_name(client: Client) -> str:
    rows = client.table("office_settings").select("practice_name").limit(1).execute().data
    return (rows[0].get("practice_name") if rows else None) or "Dental Office"


def load_calls_and_tasks(
    client: Client, start: datetime, end: datetime
) -> tuple[list[dict], list[dict]]:
    # created_at because older records may have call_started_at NULL.
    calls: list[dict[str, Any]] = (
        client.table("calls")
        .select("*")
        .gte("created_at", start.isoformat())
        .lte("created_at", end.isoformat())
        .order("created_at", desc=True)
        .limit(CALL_LIMIT)
        .execute()
        .data
        or []
    )

    # Only granted-consent calls are eligible for detailed AI info and tasks.
    granted_ids = [
        c["id"] for c in calls if (c.get("consent_status") or "").lower().strip() == "granted"
    ]
    tasks: list[dict[str, Any]] = []
    if granted_ids:
        tasks = (
            client.table("follow_up_tasks")
            .select("*")
            .in_("call_id", granted_ids)
            .order("created_at", desc=True)
            .execute()
            .data
            or []
        )
    return calls, tasks


def update_task_status(client: Client, task: dict, new_status: str) -> None:
    task_update, call_status = new_task_fields(new_status)
    client.table("follow_up_tasks").update(task_update).eq("id", task["id"]).execute()
    if task.get("call_id") is not None:
        client.table("calls").update(
            {"follow_up_status": call_status, "updated_at": task_update["updated_at"]}
        ).eq("id", task["call_id"]).execute()
