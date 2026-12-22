"""Unsupervised anomaly detection on Audit Logs using Scikit-Learn IsolationForest.

How it works:
1. Aggregates audit logs per (user_id, date) into 5 numerical security features:
   - total_actions: total events logged that day
   - off_hours_count: actions between 22:00 and 06:00
   - denied_count: ACCESS_DENIED events (failed RBAC probes)
   - confidential_access_count: reads/queries touching Confidential docs
   - burst_rate: max actions inside any 5-minute sliding window
2. Fits Scikit-Learn's IsolationForest to isolate rare, suspicious patterns.
3. Converts anomaly decision scores into a 0-100 risk score and produces
   plain-English reasons so security reviewers can act immediately.
"""

from collections import defaultdict
from datetime import datetime, timedelta

import numpy as np
from sklearn.ensemble import IsolationForest
from sqlalchemy.orm import Session

from app.models import AuditLog


def _compute_burst_rate(timestamps: list[datetime], window_minutes: int = 5) -> int:
    """Return the maximum number of events within any sliding N-minute window."""
    if not timestamps:
        return 0
    sorted_ts = sorted(timestamps)
    window = timedelta(minutes=window_minutes)
    left = 0
    best = 1
    for right in range(len(sorted_ts)):
        while sorted_ts[right] - sorted_ts[left] > window:
            left += 1
        best = max(best, right - left + 1)
    return best


def _build_reason(row: dict) -> str:
    """Generate a clear, human-readable explanation for a flagged activity."""
    reasons: list[str] = []
    if row["off_hours_count"] >= 4:
        reasons.append(f"Off-hours spike ({row['off_hours_count']} events between 22:00-06:00)")
    if row["denied_count"] >= 2:
        reasons.append(f"Repeated ACCESS_DENIED attempts ({row['denied_count']})")
    if row["confidential_access_count"] >= 4:
        reasons.append(f"Heavy Confidential access ({row['confidential_access_count']} docs)")
    if row["burst_rate"] >= 6:
        reasons.append(f"Rapid burst activity ({row['burst_rate']} actions in 5 min)")
    if row["total_actions"] >= 18:
        reasons.append(f"Unusually high daily volume ({row['total_actions']} total actions)")
    return "; ".join(reasons) if reasons else "Statistically unusual access pattern vs. baseline"


def _severity_label(risk_score: int) -> str:
    """Map numeric risk score (0-100) to severity badge."""
    if risk_score >= 80:
        return "Critical"
    if risk_score >= 60:
        return "High"
    if risk_score >= 40:
        return "Medium"
    return "Low"


def detect_anomalies(db: Session, max_results: int = 12) -> list[dict]:
    """Run IsolationForest on audit logs and return ranked suspicious sessions."""
    logs = db.query(AuditLog).order_by(AuditLog.timestamp.asc()).all()
    if not logs:
        return []

    # Group logs by (user_email, YYYY-MM-DD)
    buckets: dict[tuple[str, str], dict] = defaultdict(
        lambda: {
            "user_id": None,
            "user_email": "unknown",
            "role": "anonymous",
            "date": "",
            "total_actions": 0,
            "off_hours_count": 0,
            "denied_count": 0,
            "confidential_access_count": 0,
            "timestamps": [],
        }
    )

    for entry in logs:
        email = entry.user_email or f"user_{entry.user_id or 'anon'}"
        day_str = entry.timestamp.strftime("%Y-%m-%d")
        key = (email, day_str)
        b = buckets[key]
        b["user_id"] = entry.user_id
        b["user_email"] = email
        b["role"] = entry.role
        b["date"] = day_str
        b["total_actions"] += 1
        b["timestamps"].append(entry.timestamp)

        hour = entry.timestamp.hour
        if hour >= 22 or hour < 6:
            b["off_hours_count"] += 1
        if entry.action == "ACCESS_DENIED" or entry.status == "DENIED":
            b["denied_count"] += 1
        if entry.sensitivity == "Confidential":
            b["confidential_access_count"] += 1

    rows = []
    for b in buckets.values():
        b["burst_rate"] = _compute_burst_rate(b["timestamps"])
        rows.append(b)

    feature_matrix = np.array(
        [
            [
                r["total_actions"],
                r["off_hours_count"],
                r["denied_count"],
                r["confidential_access_count"],
                r["burst_rate"],
            ]
            for r in rows
        ],
        dtype=np.float64,
    )

    # Fit IsolationForest when enough daily buckets exist
    if len(rows) >= 5:
        model = IsolationForest(
            n_estimators=100,
            contamination=0.22,
            random_state=42,
        )
        preds = model.fit_predict(feature_matrix)  # -1 = anomaly, 1 = normal
        raw_scores = model.decision_function(feature_matrix)  # lower = more anomalous

        # Normalize decision scores to 0..100 risk score
        min_s, max_s = float(raw_scores.min()), float(raw_scores.max())
        spread = (max_s - min_s) if max_s > min_s else 1.0
        alerts: list[dict] = []

        for r, pred, score in zip(rows, preds, raw_scores):
            norm_risk = int(round(((max_s - float(score)) / spread) * 95))
            # Also blend rule-based floor for unmistakably risky patterns
            rule_boost = (
                (20 if r["denied_count"] >= 3 else 0)
                + (20 if r["off_hours_count"] >= 5 else 0)
                + (15 if r["burst_rate"] >= 7 else 0)
            )
            risk_score = min(99, max(5, max(norm_risk, rule_boost)))

            if pred == -1 or risk_score >= 55:
                alerts.append({
                    "user_id": r["user_id"],
                    "user_email": r["user_email"],
                    "role": r["role"],
                    "date": r["date"],
                    "risk_score": risk_score,
                    "severity": _severity_label(risk_score),
                    "total_actions": r["total_actions"],
                    "off_hours_count": r["off_hours_count"],
                    "denied_count": r["denied_count"],
                    "confidential_access_count": r["confidential_access_count"],
                    "burst_rate": r["burst_rate"],
                    "reason": _build_reason(r),
                })

        alerts.sort(key=lambda a: a["risk_score"], reverse=True)
        return alerts[:max_results]

    # Simple fallback when very few logs exist (fresh empty DB)
    alerts = []
    for r in rows:
        score = min(
            99,
            r["denied_count"] * 20
            + r["off_hours_count"] * 12
            + r["burst_rate"] * 5,
        )
        if score >= 40:
            alerts.append({
                "user_id": r["user_id"],
                "user_email": r["user_email"],
                "role": r["role"],
                "date": r["date"],
                "risk_score": score,
                "severity": _severity_label(score),
                "total_actions": r["total_actions"],
                "off_hours_count": r["off_hours_count"],
                "denied_count": r["denied_count"],
                "confidential_access_count": r["confidential_access_count"],
                "burst_rate": r["burst_rate"],
                "reason": _build_reason(r),
            })
    alerts.sort(key=lambda a: a["risk_score"], reverse=True)
    return alerts[:max_results]
