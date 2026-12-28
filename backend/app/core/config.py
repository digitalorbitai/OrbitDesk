"""Environment configuration, read on demand so tests can patch the environment."""

from __future__ import annotations

import os
from dataclasses import dataclass
from enum import StrEnum

from dotenv import load_dotenv

from app.core.constants import DEFAULT_CORS_ORIGIN, SUPABASE_SCHEMA

load_dotenv()


class EnvVar(StrEnum):
    """Names of environment variables the backend reads."""

    SUPABASE_URL = "SUPABASE_URL"
    SUPABASE_PUBLISHABLE_KEY = "SUPABASE_PUBLISHABLE_KEY"
    SUPABASE_SECRET_KEY = "SUPABASE_SECRET_KEY"
    # Older name, still honoured during migration to secret keys.
    LEGACY_SUPABASE_SERVICE_ROLE_KEY = "SUPABASE_SERVICE_ROLE_KEY"
    SUPABASE_SCHEMA = "SUPABASE_SCHEMA"
    VAPI_WEBHOOK_SECRET = "VAPI_WEBHOOK_SECRET"
    VAPI_PRIVATE_API_KEY = "VAPI_PRIVATE_API_KEY"
    VAPI_ASSISTANT_ID = "VAPI_ASSISTANT_ID"
    CORS_ALLOWED_ORIGINS = "CORS_ALLOWED_ORIGINS"
    LOGIN_GEO_MODE = "LOGIN_GEO_MODE"
    LOGIN_GEO_DB_PATH = "LOGIN_GEO_DB_PATH"
    LOGIN_GEO_TRAVEL_OVERRIDE_EMAIL = "LOGIN_GEO_TRAVEL_OVERRIDE_EMAIL"
    LOGIN_GEO_TRAVEL_OVERRIDE_UNTIL = "LOGIN_GEO_TRAVEL_OVERRIDE_UNTIL"
    LOGIN_GEO_TRAVEL_OVERRIDE_SCOPE = "LOGIN_GEO_TRAVEL_OVERRIDE_SCOPE"
    # Older names, still honoured so existing .env files keep working.
    LEGACY_SUPABASE_URL = "NEXT_PUBLIC_SUPABASE_URL"
    LEGACY_SUPABASE_PUBLISHABLE_KEY = "NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY"


def env(name: EnvVar) -> str | None:
    """Value of an environment variable, or None when unset/empty."""
    return os.environ.get(name.value) or None


@dataclass(frozen=True)
class Settings:
    supabase_url: str | None
    supabase_publishable_key: str | None
    supabase_secret_key: str | None
    supabase_schema: str
    vapi_webhook_secret: str | None
    cors_allowed_origins: tuple[str, ...]


def get_settings() -> Settings:
    origins = env(EnvVar.CORS_ALLOWED_ORIGINS) or DEFAULT_CORS_ORIGIN
    return Settings(
        supabase_url=env(EnvVar.SUPABASE_URL) or env(EnvVar.LEGACY_SUPABASE_URL),
        supabase_publishable_key=env(EnvVar.SUPABASE_PUBLISHABLE_KEY)
        or env(EnvVar.LEGACY_SUPABASE_PUBLISHABLE_KEY),
        supabase_secret_key=env(EnvVar.SUPABASE_SECRET_KEY)
        or env(EnvVar.LEGACY_SUPABASE_SERVICE_ROLE_KEY),
        supabase_schema=env(EnvVar.SUPABASE_SCHEMA) or SUPABASE_SCHEMA,
        vapi_webhook_secret=env(EnvVar.VAPI_WEBHOOK_SECRET),
        cors_allowed_origins=tuple(o.strip() for o in origins.split(",") if o.strip()),
    )
