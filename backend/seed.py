"""Idempotent seed script for AuditLens demo environment.

Creates:
- 3 demo users: admin, analyst, viewer
- 6 realistic enterprise documents across Finance, HR, Legal, Engineering, Policy
  (saved to disk, stored in PostgreSQL/SQLite, and indexed in ChromaDB)
- 145+ synthetic audit logs over the past 10 days, INCLUDING injected
  anomalous behavior (midnight mass-downloads & repeated ACCESS_DENIED probes)
  so the Isolation Forest detector flags meaningful alerts out of the box.
"""

import random
from datetime import datetime, timedelta, timezone

from app.ai.classifier import analyze_document
from app.ai.rag import index_document
from app.auth import hash_password
from app.config import get_settings
from app.database import Base, SessionLocal, engine
from app.models import AuditLog, Document, User

settings = get_settings()

DEMO_USERS = [
    ("admin@auditlens.local", "Maya Rao (Admin)", "Admin@123", "admin"),
    ("analyst@auditlens.local", "Rohan Verma (Analyst)", "Analyst@123", "analyst"),
    ("viewer@auditlens.local", "Aisha Nair (Viewer)", "Viewer@123", "viewer"),
]

SAMPLE_DOCS = [
    {
        "title": "Q4 2026 Financial Revenue Forecast",
        "filename": "q4_2026_revenue_forecast.md",
        "category": "Finance",
        "sensitivity": "Confidential",
        "content": (
            "# Q4 2026 Financial Revenue Forecast (Confidential)\n\n"
            "Projected quarterly revenue is $14.8M with an operating EBITDA margin of 21.4%. "
            "Enterprise SaaS subscriptions represent 78% of recurring cash flow, while "
            "compliance add-on modules grew 34% quarter-over-quarter. "
            "This forecast is restricted to Finance leadership and executive board review prior to earnings."
        ),
    },
    {
        "title": "Employee Onboarding & Benefits Handbook",
        "filename": "employee_onboarding_handbook.md",
        "category": "HR",
        "sensitivity": "Internal",
        "content": (
            "# Employee Onboarding & Benefits Handbook\n\n"
            "All full-time employees receive comprehensive health insurance, 22 days of paid time off (PTO), "
            "and a $1,200 annual learning stipend. During week one, new hires complete security awareness "
            "training, laptop MFA setup, and meet their assigned buddy for a structured 30-60-90 day plan."
        ),
    },
    {
        "title": "Enterprise Information Security Policy",
        "filename": "infosec_rbac_policy.md",
        "category": "Policy",
        "sensitivity": "Public",
        "content": (
            "# Enterprise Information Security Policy\n\n"
            "AuditLens enforces Role-Based Access Control (RBAC) across all enterprise repositories. "
            "Multi-factor authentication (MFA) is mandatory for privileged roles. "
            "All document views, semantic searches, uploads, and access denials are written to an "
            "immutable audit log retained for 365 days to meet SOC 2 and ISO 27001 requirements."
        ),
    },
    {
        "title": "Vendor Master Services Agreement (NDA)",
        "filename": "vendor_msa_nda.md",
        "category": "Legal",
        "sensitivity": "Confidential",
        "content": (
            "# Vendor Master Services Agreement & Mutual NDA (Confidential)\n\n"
            "Both parties agree to protect proprietary technical data, customer records, and pricing terms "
            "for a period of five years following termination. Indemnification liability is capped at 12 months "
            "of total contract fees. Disputes shall be resolved through binding arbitration under governing law."
        ),
    },
    {
        "title": "Microservices Deployment & SRE Runbook",
        "filename": "microservices_sre_runbook.md",
        "category": "Engineering",
        "sensitivity": "Internal",
        "content": (
            "# Microservices Deployment & SRE Runbook\n\n"
            "Production services run on Kubernetes with automated CI/CD rollouts and PostgreSQL read replicas. "
            "If API p95 latency exceeds 400ms for more than 5 minutes, SRE on-call should inspect pod autoscaling "
            "thresholds, review recent schema migrations, and verify ChromaDB vector index memory usage."
        ),
    },
    {
        "title": "Executive Compensation Bands 2027",
        "filename": "exec_compensation_bands_2027.md",
        "category": "HR",
        "sensitivity": "Confidential",
        "content": (
            "# Executive Compensation Bands 2027 (Confidential)\n\n"
            "Updated salary bands and equity vesting schedules for Director, VP, and C-suite roles. "
            "Bonus multipliers depend on annual net revenue retention targets and security audit scores. "
            "Strictly confidential: do not share outside HR Compensation Committee and Executive Leadership."
        ),
    },
]


def seed() -> None:
    """Populate database and ChromaDB with demo users, docs, and audit logs."""
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    rng = random.Random(42)

    try:
        # 1. Seed demo users
        users_by_email: dict[str, User] = {}
        for email, full_name, password, role in DEMO_USERS:
            user = db.query(User).filter(User.email == email).first()
            if not user:
                user = User(
                    email=email,
                    full_name=full_name,
                    password_hash=hash_password(password),
                    role=role,
                )
                db.add(user)
                db.commit()
                db.refresh(user)
            users_by_email[email] = user

        # 2. Seed sample documents if none exist
        docs: list[Document] = db.query(Document).all()
        if not docs:
            admin = users_by_email["admin@auditlens.local"]
            for sample in SAMPLE_DOCS:
                file_path = settings.UPLOAD_DIR / sample["filename"]
                file_path.write_text(sample["content"], encoding="utf-8")

                meta = analyze_document(
                    sample["content"],
                    override_sensitivity=sample["sensitivity"],
                )
                doc = Document(
                    title=sample["title"],
                    filename=sample["filename"],
                    file_path=str(file_path),
                    file_type="md",
                    category=sample["category"],
                    sensitivity=sample["sensitivity"],
                    tags=", ".join(meta["tags"]),
                    summary=meta["summary"],
                    content_text=sample["content"],
                    chunk_count=0,
                    uploaded_by=admin.id,
                )
                db.add(doc)
                db.commit()
                db.refresh(doc)

                chunks = index_document(
                    document_id=doc.id,
                    title=doc.title,
                    category=doc.category,
                    sensitivity=doc.sensitivity,
                    text=sample["content"],
                )
                doc.chunk_count = chunks
                db.commit()
                db.refresh(doc)
                docs.append(doc)

        # 3. Seed synthetic audit logs (idempotent check)
        existing_log_count = db.query(AuditLog).count()
        if existing_log_count >= 50:
            print(f"[seed] Already seeded ({len(docs)} docs, {existing_log_count} audit logs).")
            return

        now = datetime.now(timezone.utc).replace(tzinfo=None)
        admin = users_by_email["admin@auditlens.local"]
        analyst = users_by_email["analyst@auditlens.local"]
        viewer = users_by_email["viewer@auditlens.local"]
        conf_docs = [d for d in docs if d.sensitivity == "Confidential"]
        non_conf_docs = [d for d in docs if d.sensitivity != "Confidential"]

        normal_logs: list[AuditLog] = []
        # Normal weekday business-hours activity across the last 10 days (120 events)
        for day_offset in range(9, -1, -1):
            base_day = (now - timedelta(days=day_offset)).replace(
                hour=9, minute=0, second=0, microsecond=0
            )
            for _ in range(12):
                user = rng.choice([admin, analyst, viewer])
                doc = rng.choice(docs if user.role != "viewer" else non_conf_docs)
                action = rng.choice(["VIEW", "VIEW", "SEARCH", "AI_QUERY", "LOGIN"])
                event_time = base_day + timedelta(
                    hours=rng.randint(0, 8),
                    minutes=rng.randint(0, 59),
                )
                # Keep timestamps in the past
                if event_time > now:
                    event_time = now - timedelta(minutes=rng.randint(5, 90))
                normal_logs.append(
                    AuditLog(
                        user_id=user.id,
                        user_email=user.email,
                        role=user.role,
                        action=action,
                        document_id=doc.id if action != "LOGIN" else None,
                        sensitivity=doc.sensitivity if action != "LOGIN" else None,
                        ip_address=f"10.24.1.{rng.randint(10, 45)}",
                        status="SUCCESS",
                        details=f"Routine {action.lower()} on '{doc.title}'" if action != "LOGIN" else "User logged in",
                        timestamp=event_time,
                    )
                )

        # Injected Anomaly #1: Midnight mass-access of Confidential docs by analyst (2 days ago)
        anomaly_day_1 = (now - timedelta(days=2)).replace(hour=1, minute=12, second=0, microsecond=0)
        for i in range(14):
            doc = rng.choice(conf_docs)
            normal_logs.append(
                AuditLog(
                    user_id=analyst.id,
                    user_email=analyst.email,
                    role=analyst.role,
                    action="VIEW" if i % 2 == 0 else "AI_QUERY",
                    document_id=doc.id,
                    sensitivity=doc.sensitivity,
                    ip_address="198.51.100.77",
                    status="SUCCESS",
                    details=f"Burst off-hours access to Confidential doc '{doc.title}'",
                    timestamp=anomaly_day_1 + timedelta(seconds=i * 18),
                )
            )

        # Injected Anomaly #2: Repeated ACCESS_DENIED probes on Confidential docs by viewer (1 day ago)
        anomaly_day_2 = (now - timedelta(days=1)).replace(hour=23, minute=40, second=0, microsecond=0)
        for i in range(9):
            doc = rng.choice(conf_docs)
            normal_logs.append(
                AuditLog(
                    user_id=viewer.id,
                    user_email=viewer.email,
                    role=viewer.role,
                    action="ACCESS_DENIED",
                    document_id=doc.id,
                    sensitivity=doc.sensitivity,
                    ip_address="203.0.113.42",
                    status="DENIED",
                    details=f"Viewer blocked from Confidential doc '{doc.title}'",
                    timestamp=anomaly_day_2 + timedelta(seconds=i * 25),
                )
            )

        db.add_all(normal_logs)
        db.commit()
        print(
            f"[seed] Complete: {len(users_by_email)} users, {len(docs)} documents, "
            f"{len(normal_logs)} audit logs created (with 2 injected anomaly spikes)."
        )
    finally:
        db.close()


if __name__ == "__main__":
    seed()
