"""Supabase client factories."""

from __future__ import annotations

from functools import lru_cache

from supabase import Client, create_client

from app.core.config import get_settings
from app.core.error_messages import ErrorMessage


class ConfigurationError(RuntimeError):
    """Required configuration is missing."""


@lru_cache(maxsize=1)
def get_service_client() -> Client:
    """Service-role client (bypasses RLS). Server-side use only: the webhook
    and the best-effort last-login stamp at sign-in."""
    settings = get_settings()
    if not settings.supabase_url or not settings.supabase_service_role_key:
        raise ConfigurationError(ErrorMessage.CONFIGURATION_MISSING)
    return create_client(settings.supabase_url, settings.supabase_service_role_key)


def create_user_client(access_token: str | None = None) -> Client:
    """New publishable-key client, optionally acting as the signed-in user.

    Never share or cache these: each carries one user's credentials, so row-level
    security applies exactly as if that user queried Supabase themselves.
    """
    settings = get_settings()
    if not settings.supabase_url or not settings.supabase_publishable_key:
        raise ConfigurationError(ErrorMessage.CONFIGURATION_MISSING)
    client = create_client(settings.supabase_url, settings.supabase_publishable_key)
    if access_token:
        client.postgrest.auth(access_token)
    return client
