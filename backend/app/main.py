"""FastAPI entry point: `uvicorn app.main:app --reload` (run from backend/)."""

import logging

from fastapi import FastAPI

from app.api.routes.vapi_webhook import router as vapi_webhook_router
from app.core.constants import API_TITLE, API_VERSION, HEALTH_PATH, HEALTH_STATUS_OK

logging.basicConfig(level=logging.INFO)

app = FastAPI(title=API_TITLE, version=API_VERSION)
app.include_router(vapi_webhook_router)


@app.get(HEALTH_PATH)
def health() -> dict[str, str]:
    return {"status": HEALTH_STATUS_OK}
