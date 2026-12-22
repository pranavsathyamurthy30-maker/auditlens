"""Analytics, Isolation Forest anomaly alerts, audit logs, and CSV/PDF exports."""

from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.ai.anomaly import detect_anomalies
from app.auth import allowed_sensitivities_for, get_current_user, require_roles
from app.database import get_db
from app.models import AuditLog, Document, User
from app.schemas import AnomalyAlert, AuditLogResponse
from app.utils.reports import build_audit_csv, build_compliance_pdf

router = APIRouter(prefix="/api/analytics", tags=["Analytics & Compliance"])


@router.get("/overview")
def get_overview(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Return KPI metrics, 14-day access trends, and category distribution."""
    allowed = allowed_sensitivities_for(current_user.role)
    visible_docs = db.query(Document).filter(Document.sensitivity.in_(allowed)).all()
    all_logs = db.query(AuditLog).order_by(AuditLog.timestamp.asc()).all()
    active_users = db.query(User).count()

    now = datetime.now(timezone.utc).replace(tzinfo=None)
    today_str = now.strftime("%Y-%m-%d")

    queries_today = sum(
        1
        for log in all_logs
        if log.timestamp.strftime("%Y-%m-%d") == today_str
        and log.action in {"SEARCH", "AI_QUERY", "VIEW"}
    )
    denied_count = sum(1 for log in all_logs if log.status == "DENIED")

    anomalies = detect_anomalies(db)

    # Category distribution chart
    cat_counts = Counter(d.category for d in visible_docs)
    category_distribution = [
        {"category": cat, "count": count} for cat, count in sorted(cat_counts.items())
    ]

    # Sensitivity distribution chart
    sens_counts = Counter(d.sensitivity for d in visible_docs)
    sensitivity_distribution = [
        {"sensitivity": s, "count": sens_counts.get(s, 0)}
        for s in ["Public", "Internal", "Confidential"]
        if sens_counts.get(s, 0) > 0
    ]

    # Daily access trend for the last 10 days
    day_buckets: dict[str, dict] = defaultdict(
        lambda: {"views": 0, "queries": 0, "denied": 0}
    )
    for offset in range(9, -1, -1):
        day = (now - timedelta(days=offset)).strftime("%Y-%m-%d")
        _ = day_buckets[day]

    for log in all_logs:
        day = log.timestamp.strftime("%Y-%m-%d")
        if day not in day_buckets:
            continue
        if log.action == "VIEW":
            day_buckets[day]["views"] += 1
        elif log.action in {"SEARCH", "AI_QUERY"}:
            day_buckets[day]["queries"] += 1
        elif log.action == "ACCESS_DENIED" or log.status == "DENIED":
            day_buckets[day]["denied"] += 1

    access_trends = [
        {
            "date": day[5:],  # MM-DD for clean chart axis
            "views": stats["views"],
            "queries": stats["queries"],
            "denied": stats["denied"],
        }
        for day, stats in sorted(day_buckets.items())
    ]

    return {
        "kpis": {
            "total_documents": len(visible_docs),
            "active_users": active_users,
            "queries_today": queries_today,
            "flagged_anomalies": len(anomalies),
            "access_denied_events": denied_count,
            "total_audit_events": len(all_logs),
        },
        "access_trends": access_trends,
        "category_distribution": category_distribution,
        "sensitivity_distribution": sensitivity_distribution,
    }


@router.get("/anomalies", response_model=list[AnomalyAlert])
def get_anomalies(
    current_user: User = Depends(require_roles(["admin", "analyst"])),
    db: Session = Depends(get_db),
):
    """Return suspicious user activity flagged by Isolation Forest."""
    return detect_anomalies(db)


@router.get("/audit-logs", response_model=list[AuditLogResponse])
def get_audit_logs(
    action: Optional[str] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    role: Optional[str] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    current_user: User = Depends(require_roles(["admin"])),
    db: Session = Depends(get_db),
):
    """Return full compliance audit logs (strictly admin only)."""
    query = db.query(AuditLog)
    if action:
        query = query.filter(AuditLog.action == action)
    if status_filter:
        query = query.filter(AuditLog.status == status_filter)
    if role:
        query = query.filter(AuditLog.role == role)
    return query.order_by(AuditLog.timestamp.desc()).limit(limit).all()


@router.get("/export/csv")
def export_csv(
    current_user: User = Depends(require_roles(["admin", "analyst"])),
    db: Session = Depends(get_db),
):
    """Download compliance audit logs as a CSV file."""
    logs = db.query(AuditLog).order_by(AuditLog.timestamp.desc()).limit(500).all()
    csv_data = build_audit_csv(logs)
    return Response(
        content=csv_data,
        media_type="text/csv",
        headers={
            "Content-Disposition": 'attachment; filename="auditlens_compliance_report.csv"'
        },
    )


@router.get("/export/pdf")
def export_pdf(
    current_user: User = Depends(require_roles(["admin", "analyst"])),
    db: Session = Depends(get_db),
):
    """Download an executive compliance report as a PDF file."""
    logs = db.query(AuditLog).order_by(AuditLog.timestamp.desc()).limit(200).all()
    anomalies = detect_anomalies(db)
    total_docs = db.query(Document).count()
    active_users = db.query(User).count()

    pdf_bytes = build_compliance_pdf(
        logs=logs,
        anomalies=anomalies,
        total_docs=total_docs,
        active_users=active_users,
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": 'attachment; filename="auditlens_compliance_report.pdf"'
        },
    )
