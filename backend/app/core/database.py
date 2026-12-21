"""Supabase client factories."""

from __future__ import annotations

from functools import lru_cache

from supabase import Client, ClientOptions, create_client

from app.core.config import Settings, get_settings
from app.core.constants import SUPABASE_SCHEMA
from app.core.error_messages import ErrorMessage


class ConfigurationError(RuntimeError):
    """Required configuration is missing."""


def _client_options(settings: Settings) -> ClientOptions:
    """Pin every PostgREST request to the dedicated orbitDesk schema.

    supabase-py 2.x accepts ``ClientOptions(schema=...)`` and postgrest-py
    turns that into Accept-Profile/Content-Profile headers. Refuse any other
    schema so a stale environment cannot silently fall back to ``public``
    (where OrbitSales objects live in the DigitalOrbit project).
    """
    if settings.supabase_schema != SUPABASE_SCHEMA:
        raise ConfigurationError(ErrorMessage.CONFIGURATION_MISSING)
    return ClientOptions(schema=SUPABASE_SCHEMA)


@lru_cache(maxsize=1)
def get_service_client() -> Client:
    """Service-role client (bypasses RLS). Server-side use only: the webhook
    and the best-effort last-login stamp at sign-in."""
    settings = get_settings()
    if not settings.supabase_url or not settings.supabase_service_role_key:
        raise ConfigurationError(ErrorMessage.CONFIGURATION_MISSING)
    return create_client(
        settings.supabase_url,
        settings.supabase_service_role_key,
        options=_client_options(settings),
    )


def create_user_client(access_token: str | None = None) -> Client:
    """New publishable-key client, optionally acting as the signed-in user.

    Never share or cache these: each carries one user's credentials, so row-level
    security applies exactly as if that user queried Supabase themselves.
    """
    settings = get_settings()
    if not settings.supabase_url or not settings.supabase_publishable_key:
        raise ConfigurationError(ErrorMessage.CONFIGURATION_MISSING)
    client = create_client(
        settings.supabase_url,
        settings.supabase_publishable_key,
        options=_client_options(settings),
    )
    if access_token:
        client.postgrest.auth(access_token)
    return client
