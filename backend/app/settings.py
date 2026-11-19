"""Environment configuration, read lazily so tests can patch the environment."""

from __future__ import annotations

import os
from functools import lru_cache

from dotenv import load_dotenv

load_dotenv()

# Vapi structured output used for the call analysis.
STRUCTURED_OUTPUT_ID = "c0273a68-cc9a-4a26-8c2e-05957923b236"


def webhook_secret() -> str | None:
    return os.environ.get("VAPI_WEBHOOK_SECRET") or None


def supabase_url() -> str | None:
    return os.environ.get("NEXT_PUBLIC_SUPABASE_URL") or None


def supabase_service_key() -> str | None:
    return os.environ.get("SUPABASE_SERVICE_ROLE_KEY") or None


@lru_cache(maxsize=1)
def get_service_client():
    """Service-role Supabase client (bypasses RLS). Server-side only."""
    from supabase import create_client

    url, key = supabase_url(), supabase_service_key()
    if not url or not key:
        raise RuntimeError("Supabase configuration missing")
    return create_client(url, key)
