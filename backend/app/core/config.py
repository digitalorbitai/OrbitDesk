"""Environment configuration, read on demand so tests can patch the environment."""

from __future__ import annotations

import os
from dataclasses import dataclass
from enum import StrEnum

from dotenv import load_dotenv

load_dotenv()


class EnvVar(StrEnum):
    """Names of environment variables the backend reads."""

    SUPABASE_URL = "NEXT_PUBLIC_SUPABASE_URL"
    SUPABASE_SERVICE_ROLE_KEY = "SUPABASE_SERVICE_ROLE_KEY"
    VAPI_WEBHOOK_SECRET = "VAPI_WEBHOOK_SECRET"
    VAPI_PRIVATE_API_KEY = "VAPI_PRIVATE_API_KEY"
    VAPI_ASSISTANT_ID = "VAPI_ASSISTANT_ID"


def env(name: EnvVar) -> str | None:
    """Value of an environment variable, or None when unset/empty."""
    return os.environ.get(name.value) or None


@dataclass(frozen=True)
class Settings:
    supabase_url: str | None
    supabase_service_role_key: str | None
    vapi_webhook_secret: str | None


def get_settings() -> Settings:
    return Settings(
        supabase_url=env(EnvVar.SUPABASE_URL),
        supabase_service_role_key=env(EnvVar.SUPABASE_SERVICE_ROLE_KEY),
        vapi_webhook_secret=env(EnvVar.VAPI_WEBHOOK_SECRET),
    )
