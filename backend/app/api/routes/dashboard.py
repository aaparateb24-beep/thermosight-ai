from collections import defaultdict
from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.entities import (
    AnomalyResult,
    Equipment,
    Inspection,
    InspectionReport,
    ThermalImage,
    User,
)

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("/summary")
def dashboard_summary(
    granularity: str = Query(default="daily", pattern="^(daily|weekly|monthly)$"),
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    total_equipment = db.query(Equipment).count()
    total_inspections = db.query(Inspection).count()
    images_processed = db.query(ThermalImage).count()
    anomalies_flagged = db.query(Inspection).filter(Inspection.anomaly_status == "anomaly_flagged").count()
    pending_review = db.query(Inspection).filter(Inspection.review_status.in_(["pending_review", "escalated"])).count()
    total_reports = db.query(InspectionReport).count()

    # Status distribution (workflow states, NOT diagnoses)
    all_inspections = db.query(Inspection).order_by(Inspection.inspection_date.desc()).all()
    status_counts = {
        "no_anomaly_flagged": 0,
        "anomaly_flagged": 0,
        "pending_review": 0,
        "processing_failed": 0,
    }
    for insp in all_inspections:
        if insp.processing_status == "failed" or insp.anomaly_status == "failed":
            status_counts["processing_failed"] += 1
        elif insp.anomaly_status == "anomaly_flagged":
            status_counts["anomaly_flagged"] += 1
        elif insp.anomaly_status == "no_anomaly_flagged":
            status_counts["no_anomaly_flagged"] += 1
        else:
            status_counts["pending_review"] += 1

    # Activity time series from actual DB rows
    buckets = defaultdict(lambda: {"inspections": 0, "anomalies_flagged": 0})
    now = datetime.now(timezone.utc)
    if granularity == "daily":
        for d in range(13, -1, -1):
            day_str = (now - timedelta(days=d)).strftime("%Y-%m-%d")
            _ = buckets[day_str]
        for insp in all_inspections:
            key = insp.inspection_date.strftime("%Y-%m-%d")
            if key in buckets:
                buckets[key]["inspections"] += 1
                if insp.anomaly_status == "anomaly_flagged":
                    buckets[key]["anomalies_flagged"] += 1
    elif granularity == "weekly":
        for w in range(7, -1, -1):
            dt = now - timedelta(weeks=w)
            iso_y, iso_w, _ = dt.isocalendar()
            _ = buckets[f"{iso_y}-W{iso_w:02d}"]
        for insp in all_inspections:
            iso_y, iso_w, _ = insp.inspection_date.isocalendar()
            key = f"{iso_y}-W{iso_w:02d}"
            if key in buckets:
                buckets[key]["inspections"] += 1
                if insp.anomaly_status == "anomaly_flagged":
                    buckets[key]["anomalies_flagged"] += 1
    else:
        for m in range(5, -1, -1):
            dt = (now.replace(day=1) - timedelta(days=28 * m))
            _ = buckets[dt.strftime("%Y-%m")]
        for insp in all_inspections:
            key = insp.inspection_date.strftime("%Y-%m")
            if key in buckets:
                buckets[key]["inspections"] += 1
                if insp.anomaly_status == "anomaly_flagged":
                    buckets[key]["anomalies_flagged"] += 1

    activity_series = [
        {"period": k, "inspections": v["inspections"], "anomalies_flagged": v["anomalies_flagged"]}
        for k, v in sorted(buckets.items())
    ]

    recent = []
    for insp in all_inspections[:8]:
        primary_img = insp.images[-1] if insp.images else None
        recent.append(
            {
                "id": insp.id,
                "inspection_code": insp.inspection_code,
                "equipment_id": insp.equipment_id,
                "equipment_name": insp.equipment.name if insp.equipment else "Unknown",
                "equipment_asset_tag": insp.equipment.asset_tag if insp.equipment else "",
                "inspection_date": insp.inspection_date.isoformat(),
                "processing_status": insp.processing_status,
                "anomaly_status": insp.anomaly_status,
                "review_status": insp.review_status,
                "engineer_name": insp.engineer.full_name if insp.engineer else "Unassigned",
                "primary_image_id": primary_img.id if primary_img else None,
            }
        )

    total_anomaly_runs = db.query(AnomalyResult).count()
    return {
        "metrics": {
            "total_equipment": total_equipment,
            "total_inspections": total_inspections,
            "images_processed": images_processed,
            "anomalies_flagged": anomalies_flagged,
            "inspections_requiring_review": pending_review,
            "total_reports": total_reports,
            "total_anomaly_runs": total_anomaly_runs,
        },
        "status_distribution": [
            {"name": "No Anomaly Flagged", "key": "no_anomaly_flagged", "value": status_counts["no_anomaly_flagged"]},
            {"name": "Anomaly Flagged", "key": "anomaly_flagged", "value": status_counts["anomaly_flagged"]},
            {"name": "Pending Review", "key": "pending_review", "value": status_counts["pending_review"]},
            {"name": "Processing Failed", "key": "processing_failed", "value": status_counts["processing_failed"]},
        ],
        "activity_series": activity_series,
        "recent_inspections": recent,
        "disclaimer": (
            "Workflow statuses indicate screening outcomes from configured analysis pipelines "
            "and do NOT represent certified equipment health diagnoses."
        ),
    }
