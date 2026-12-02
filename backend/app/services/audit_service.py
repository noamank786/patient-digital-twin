"""Audit logging service for recording dataset imports and patient/encounter changes."""
import json
import logging
from typing import Any, Dict, Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.models.models import AuditLog

logger = logging.getLogger(__name__)


def mark_service_audited(db: Session) -> None:
    """Signal PostgreSQL triggers in the current transaction that audit_logs
    were already recorded by the service layer (avoids duplicate trigger rows).
    Safe no-op on SQLite or non-PostgreSQL dialects.
    """
    try:
        bind = db.get_bind()
        if bind is not None and bind.dialect.name == "postgresql":
            db.execute(text("SET LOCAL app.audit_source = 'service'"))
    except Exception as exc:
        logger.debug("Skipping SET LOCAL app.audit_source: %s", exc)


def record_audit_log(
    db: Session,
    *,
    action: str,
    entity_type: str,
    entity_id: Optional[Any] = None,
    actor: str = "system",
    metadata: Optional[Dict[str, Any]] = None,
) -> AuditLog:
    """Stage an AuditLog entry in the current database session.

    Caller controls transaction boundaries (commit/rollback).
    Metadata must exclude sensitive clinical PHI (no names/diagnoses).
    """
    mark_service_audited(db)
    entry = AuditLog(
        actor=actor,
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id) if entity_id is not None else None,
        metadata_json=json.dumps(metadata, default=str) if metadata is not None else None,
    )
    db.add(entry)
    return entry
