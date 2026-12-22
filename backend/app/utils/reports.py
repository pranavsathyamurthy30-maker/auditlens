"""Compliance report generators (CSV & executive PDF via ReportLab)."""

import csv
import io
from datetime import datetime, timezone

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.models import AuditLog


def build_audit_csv(logs: list[AuditLog]) -> str:
    """Serialize audit log records into a downloadable CSV string."""
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "ID",
        "Timestamp (UTC)",
        "User Email",
        "Role",
        "Action",
        "Document ID",
        "Sensitivity",
        "IP Address",
        "Status",
        "Details",
    ])
    for log in logs:
        writer.writerow([
            log.id,
            log.timestamp.strftime("%Y-%m-%d %H:%M:%S"),
            log.user_email or "",
            log.role,
            log.action,
            log.document_id or "",
            log.sensitivity or "",
            log.ip_address,
            log.status,
            log.details,
        ])
    return output.getvalue()


def build_compliance_pdf(
    logs: list[AuditLog],
    anomalies: list[dict],
    total_docs: int,
    active_users: int,
) -> bytes:
    """Generate a formatted executive compliance report PDF in memory."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        leftMargin=36,
        rightMargin=36,
        topMargin=42,
        bottomMargin=36,
    )
    styles = getSampleStyleSheet()
    elements = []

    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    elements.append(Paragraph("AuditLens Compliance & Access Report", styles["Title"]))
    elements.append(Paragraph(f"Generated: {generated_at}", styles["Normal"]))
    elements.append(Spacer(1, 14))

    # Executive KPI summary table
    kpi_data = [
        ["Total Documents", "Active Users", "Audit Events", "Flagged Anomalies"],
        [str(total_docs), str(active_users), str(len(logs)), str(len(anomalies))],
    ]
    kpi_table = Table(kpi_data, colWidths=[130, 130, 130, 130])
    kpi_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F172A")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 1), (-1, 1), 13),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
    ]))
    elements.append(kpi_table)
    elements.append(Spacer(1, 18))

    # Anomalies section
    elements.append(Paragraph("Flagged Anomalies (Isolation Forest)", styles["Heading2"]))
    if anomalies:
        anom_rows = [["Date", "User", "Risk", "Severity", "Reason"]]
        for a in anomalies[:10]:
            anom_rows.append([
                a["date"],
                a["user_email"],
                f"{a['risk_score']}/100",
                a["severity"],
                a["reason"][:68],
            ])
        anom_table = Table(anom_rows, colWidths=[68, 125, 50, 58, 225])
        anom_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#991B1B")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 7.5),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#E2E8F0")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#FEF2F2")]),
        ]))
        elements.append(anom_table)
    else:
        elements.append(Paragraph("No suspicious access patterns detected.", styles["Normal"]))
    elements.append(Spacer(1, 18))

    # Recent Audit Logs section
    elements.append(Paragraph("Recent Audit Events (Latest 30)", styles["Heading2"]))
    log_rows = [["Timestamp", "User", "Role", "Action", "Status", "IP"]]
    for log in logs[:30]:
        log_rows.append([
            log.timestamp.strftime("%m-%d %H:%M"),
            (log.user_email or "anon")[:26],
            log.role,
            log.action,
            log.status,
            log.ip_address,
        ])
    log_table = Table(log_rows, colWidths=[72, 150, 56, 86, 62, 100])
    log_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E293B")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 7.5),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
    ]))
    elements.append(log_table)

    doc.build(elements)
    buffer.seek(0)
    return buffer.read()
