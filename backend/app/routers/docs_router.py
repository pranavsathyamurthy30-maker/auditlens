"""Document management endpoints with RBAC filtering, AI classification, and audit logging."""

import re
import uuid
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile, status
from sqlalchemy.orm import Session

from app.ai.classifier import analyze_document
from app.ai.rag import delete_document_vectors, index_document
from app.audit import log_action
from app.auth import (
    allowed_sensitivities_for,
    get_client_ip,
    get_current_user,
    require_roles,
)
from app.config import get_settings
from app.database import get_db
from app.models import Document, User
from app.schemas import DocumentDetail, DocumentSummary
from app.utils.text_extract import SUPPORTED_EXTENSIONS, extract_text_from_file

router = APIRouter(prefix="/api/documents", tags=["Documents"])
settings = get_settings()

VALID_SENSITIVITIES = {"Public", "Internal", "Confidential"}


def _to_summary(doc: Document) -> DocumentSummary:
    return DocumentSummary(
        id=doc.id,
        title=doc.title,
        filename=doc.filename,
        file_type=doc.file_type,
        category=doc.category,
        sensitivity=doc.sensitivity,
        tags=[t.strip() for t in doc.tags.split(",") if t.strip()],
        summary=doc.summary,
        chunk_count=doc.chunk_count,
        uploaded_by=doc.uploaded_by,
        created_at=doc.created_at,
    )


@router.post("/upload", response_model=DocumentSummary, status_code=status.HTTP_201_CREATED)
async def upload_document(
    request: Request,
    file: UploadFile = File(...),
    title: Optional[str] = Form(default=None),
    sensitivity: Optional[str] = Form(default=None),
    current_user: User = Depends(require_roles(["admin", "analyst"])),
    db: Session = Depends(get_db),
):
    """Upload a PDF/TXT/MD document, auto-classify it, and index into ChromaDB."""
    original_name = Path(file.filename or "document.txt").name
    ext = Path(original_name).suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file type '{ext}'. Allowed: PDF, TXT, MD.",
        )

    if sensitivity and sensitivity not in VALID_SENSITIVITIES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Sensitivity must be Public, Internal, or Confidential.",
        )

    safe_stem = re.sub(r"[^a-zA-Z0-9_-]", "_", Path(original_name).stem)[:60]
    stored_path = settings.UPLOAD_DIR / f"{uuid.uuid4().hex[:8]}_{safe_stem}{ext}"
    raw_bytes = await file.read()
    if not raw_bytes:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    stored_path.write_bytes(raw_bytes)

    try:
        content_text = extract_text_from_file(stored_path)
    except Exception as exc:
        stored_path.unlink(missing_ok=True)
        raise HTTPException(status_code=400, detail=f"Failed to read file: {exc}")

    if not content_text:
        content_text = f"Document {original_name} uploaded with no extractable text."

    metadata = analyze_document(content_text, override_sensitivity=sensitivity)
    doc_title = (title or Path(original_name).stem.replace("_", " ").replace("-", " ").title()).strip()

    doc = Document(
        title=doc_title,
        filename=original_name,
        file_path=str(stored_path),
        file_type=ext.lstrip("."),
        category=metadata["category"],
        sensitivity=metadata["sensitivity"],
        tags=", ".join(metadata["tags"]),
        summary=metadata["summary"],
        content_text=content_text,
        chunk_count=0,
        uploaded_by=current_user.id,
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)

    chunk_count = index_document(
        document_id=doc.id,
        title=doc.title,
        category=doc.category,
        sensitivity=doc.sensitivity,
        text=content_text,
    )
    doc.chunk_count = chunk_count
    db.commit()
    db.refresh(doc)

    log_action(
        db=db,
        user=current_user,
        action="UPLOAD",
        document_id=doc.id,
        sensitivity=doc.sensitivity,
        ip_address=get_client_ip(request),
        status="SUCCESS",
        details=f"Uploaded '{doc.title}' ({doc.category} / {doc.sensitivity}, {chunk_count} chunks)",
    )
    return _to_summary(doc)


@router.get("", response_model=list[DocumentSummary])
def list_documents(
    category: Optional[str] = None,
    sensitivity: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List documents the current user is authorized to view."""
    allowed = allowed_sensitivities_for(current_user.role)
    query = db.query(Document).filter(Document.sensitivity.in_(allowed))
    if category:
        query = query.filter(Document.category == category)
    if sensitivity and sensitivity in allowed:
        query = query.filter(Document.sensitivity == sensitivity)
    docs = query.order_by(Document.created_at.desc()).all()
    return [_to_summary(d) for d in docs]


@router.get("/{doc_id}", response_model=DocumentDetail)
def get_document(
    doc_id: int,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """View a single document; logs ACCESS_DENIED if RBAC denies access."""
    doc = db.query(Document).filter(Document.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")

    allowed = allowed_sensitivities_for(current_user.role)
    ip = get_client_ip(request)
    if doc.sensitivity not in allowed:
        log_action(
            db=db,
            user=current_user,
            action="ACCESS_DENIED",
            document_id=doc.id,
            sensitivity=doc.sensitivity,
            ip_address=ip,
            status="DENIED",
            details=f"Role '{current_user.role}' blocked from {doc.sensitivity} doc '{doc.title}'",
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Access denied. Your role cannot view '{doc.sensitivity}' documents.",
        )

    log_action(
        db=db,
        user=current_user,
        action="VIEW",
        document_id=doc.id,
        sensitivity=doc.sensitivity,
        ip_address=ip,
        status="SUCCESS",
        details=f"Viewed document '{doc.title}'",
    )

    summary = _to_summary(doc)
    return DocumentDetail(**summary.model_dump(), content_text=doc.content_text)


@router.delete("/{doc_id}", status_code=status.HTTP_200_OK)
def delete_document(
    doc_id: int,
    request: Request,
    current_user: User = Depends(require_roles(["admin"])),
    db: Session = Depends(get_db),
):
    """Delete a document (admin only) from PostgreSQL, ChromaDB, and disk."""
    doc = db.query(Document).filter(Document.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")

    title = doc.title
    sensitivity = doc.sensitivity
    Path(doc.file_path).unlink(missing_ok=True)
    delete_document_vectors(doc.id)

    db.delete(doc)
    db.commit()

    log_action(
        db=db,
        user=current_user,
        action="DELETE",
        document_id=None,
        sensitivity=sensitivity,
        ip_address=get_client_ip(request),
        status="SUCCESS",
        details=f"Deleted document '{title}' (id={doc_id})",
    )
    return {"message": f"Deleted '{title}' successfully."}
