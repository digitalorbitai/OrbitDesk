"""Supabase client factory (service role; server-side only)."""

from __future__ import annotations

from functools import lru_cache

from supabase import Client, create_client

from app.core.config import get_settings
from app.core.error_messages import ErrorMessage


class ConfigurationError(RuntimeError):
    """Required configuration is missing."""


@lru_cache(maxsize=1)
def get_service_client() -> Client:
    """Service-role client (bypasses RLS). Never expose to the browser."""
    settings = get_settings()
    if not settings.supabase_url or not settings.supabase_service_role_key:
        raise ConfigurationError(ErrorMessage.CONFIGURATION_MISSING)
    return create_client(settings.supabase_url, settings.supabase_service_role_key)
