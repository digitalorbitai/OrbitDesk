"""Best-effort security audit logging through the service-role client."""

from __future__ import annotations

import logging
from typing import Any

from app.core.database import get_service_client
from app.domain.enums import AuditEventType
from app.repositories.user_repository import UserRepository

logger = logging.getLogger(__name__)


def record_audit_event(
    event_type: AuditEventType,
    *,
    actor_id: str | None = None,
    actor_email: str | None = None,
    target_user_id: str | None = None,
    metadata: dict[str, Any] | None = None,
    repository: UserRepository | None = None,
) -> None:
    """Record an event without storing passwords or tokens.

    Login/logout remain available if audit storage is temporarily unavailable;
    user-management callers can pass their repository and inspect failures in
    logs. Deployment must verify the audit table before pilot launch.
    """
    try:
        repo = repository or UserRepository(get_service_client())
        repo.insert_audit_log({
            "actor_id": actor_id,
            "actor_email": actor_email.lower() if actor_email else None,
            "event_type": event_type.value,
            "target_user_id": target_user_id,
            "metadata": metadata or {},
        })
    except Exception as exc:  # noqa: BLE001 - audit failure must not leak details
        logger.warning("Could not record audit event %s: %s", event_type, type(exc).__name__)


def record_pdf_download(actor_id: str, actor_email: str | None, call_id: int) -> None:
    """Hook for the deferred PDF transcript download feature."""
    record_audit_event(
        AuditEventType.PDF_DOWNLOADED,
        actor_id=actor_id,
        actor_email=actor_email,
        metadata={"call_id": call_id},
    )
