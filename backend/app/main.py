"""FastAPI entry point: `uvicorn app.main:app --reload` (run from backend/).

Interactive API documentation is served at /docs (Swagger UI) and /redoc.
"""

import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.errors import register_exception_handlers
from app.api.openapi import TAGS_METADATA
from app.api.routes import auth, calls, follow_up_tasks, office_settings, users, vapi_webhook
from app.core.config import get_settings
from app.core.constants import (
    API_DESCRIPTION,
    API_TITLE,
    API_VERSION,
    HEALTH_PATH,
    HEALTH_STATUS_OK,
)
from app.domain.enums import ApiTag

logging.basicConfig(level=logging.INFO)

app = FastAPI(
    title=API_TITLE,
    version=API_VERSION,
    description=API_DESCRIPTION,
    openapi_tags=TAGS_METADATA,
)

# The dashboard runs on a different origin and sends a bearer token (no cookies).
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(get_settings().cors_allowed_origins),
    allow_methods=["GET", "POST", "PATCH", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)

register_exception_handlers(app)

for module in (auth, office_settings, calls, follow_up_tasks, users, vapi_webhook):
    app.include_router(module.router)


@app.get(
    HEALTH_PATH,
    tags=[ApiTag.SYSTEM],
    summary="Health check",
    description="Returns `{\"status\": \"ok\"}` when the service is running. Needs no authentication.",
)
def health() -> dict[str, str]:
    return {"status": HEALTH_STATUS_OK}
