"""SQLAlchemy ORM models for Users, Documents, and immutable Audit Logs."""

from datetime import datetime, timezone
from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship

from app.database import Base


def utc_now() -> datetime:
    """Return timezone-naive UTC datetime compatible with SQLite & Postgres."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class User(Base):
    """Registered platform user with an RBAC role."""

    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(255), unique=True, index=True, nullable=False)
    full_name = Column(String(150), nullable=False)
    password_hash = Column(String(255), nullable=False)
    role = Column(String(32), nullable=False, default="viewer")  # admin | analyst | viewer
    created_at = Column(DateTime, default=utc_now, nullable=False)

    documents = relationship("Document", back_populates="uploader")
    audit_logs = relationship("AuditLog", back_populates="user")


class Document(Base):
    """Uploaded enterprise document along with AI-extracted metadata."""

    __tablename__ = "documents"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(255), nullable=False, index=True)
    filename = Column(String(255), nullable=False)
    file_path = Column(String(500), nullable=False)
    file_type = Column(String(20), nullable=False)  # pdf | txt | md
    category = Column(String(64), nullable=False, index=True)  # Finance | HR | Legal | Engineering | Policy
    sensitivity = Column(String(32), nullable=False, index=True)  # Public | Internal | Confidential
    tags = Column(String(500), nullable=False, default="")  # comma-separated tags
    summary = Column(Text, nullable=False, default="")
    content_text = Column(Text, nullable=False, default="")
    chunk_count = Column(Integer, nullable=False, default=0)
    uploaded_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime, default=utc_now, nullable=False)

    uploader = relationship("User", back_populates="documents")
    audit_logs = relationship("AuditLog", back_populates="document")


class AuditLog(Base):
    """Security audit event tracking user access, queries, and denials."""

    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    user_email = Column(String(255), nullable=True)
    role = Column(String(32), nullable=False, index=True)
    action = Column(String(64), nullable=False, index=True)  # LOGIN | UPLOAD | VIEW | SEARCH | AI_QUERY | ACCESS_DENIED | DELETE
    document_id = Column(Integer, ForeignKey("documents.id", ondelete="SET NULL"), nullable=True, index=True)
    sensitivity = Column(String(32), nullable=True)
    ip_address = Column(String(64), nullable=False, default="127.0.0.1")
    status = Column(String(32), nullable=False, default="SUCCESS")  # SUCCESS | DENIED | FAILED
    details = Column(Text, nullable=False, default="")
    timestamp = Column(DateTime, default=utc_now, nullable=False, index=True)

    user = relationship("User", back_populates="audit_logs")
    document = relationship("Document", back_populates="audit_logs")
