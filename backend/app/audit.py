"""Audit logger helper to record every security-relevant platform action."""

from datetime import datetime
from typing import Optional
from sqlalchemy.orm import Session

from app.models import AuditLog, User, utc_now


def log_action(
    db: Session,
    action: str,
    user: Optional[User] = None,
    user_email: Optional[str] = None,
    role: Optional[str] = None,
    document_id: Optional[int] = None,
    sensitivity: Optional[str] = None,
    ip_address: str = "127.0.0.1",
    status: str = "SUCCESS",
    details: str = "",
    timestamp: Optional[datetime] = None,
) -> AuditLog:
    """Persist an immutable audit log entry in PostgreSQL/SQLite.

    Actions tracked: LOGIN, UPLOAD, VIEW, SEARCH, AI_QUERY, ACCESS_DENIED, DELETE.
    """
    entry = AuditLog(
        user_id=user.id if user else None,
        user_email=user.email if user else user_email,
        role=user.role if user else (role or "anonymous"),
        action=action,
        document_id=document_id,
        sensitivity=sensitivity,
        ip_address=ip_address,
        status=status,
        details=details[:500],
        timestamp=timestamp or utc_now(),
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return entry
