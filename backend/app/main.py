"""FastAPI entry point: `uvicorn app.main:app --reload` (run from backend/)."""

import logging

from fastapi import FastAPI

from .webhook import router as webhook_router

logging.basicConfig(level=logging.INFO)

app = FastAPI(title="Dental Receptionist API", version="0.2.0")
app.include_router(webhook_router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
