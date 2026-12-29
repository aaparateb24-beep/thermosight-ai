import uuid
from datetime import datetime, timezone
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.storage import get_storage
from app.database.session import get_db
from app.models.entities import (
    ImageProcessingJob,
    Inspection,
    InspectionComparison,
    InspectionReport,
    User,
)
from app.reporting.pdf_generator import generate_inspection_pdf
from app.schemas.schemas import ReportGenerateRequest, ReportOut

router = APIRouter(prefix="/reports", tags=["Reports"])


def _to_out(r: InspectionReport) -> ReportOut:
    return ReportOut(
        id=r.id,
        report_code=r.report_code,
        inspection_id=r.inspection_id,
        inspection_code=r.inspection.inspection_code if r.inspection else None,
        equipment_name=r.inspection.equipment.name if r.inspection and r.inspection.equipment else None,
        file_size_bytes=r.file_size_bytes,
        model_version_summary=r.model_version_summary,
        created_at=r.created_at,
    )


@router.get("", response_model=List[ReportOut])
def list_reports(
    inspection_id: Optional[str] = None,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(InspectionReport)
    if inspection_id:
        q = q.filter(InspectionReport.inspection_id == inspection_id)
    return [_to_out(r) for r in q.order_by(InspectionReport.created_at.desc()).all()]


@router.post("/generate/{inspection_id}", response_model=ReportOut, status_code=status.HTTP_201_CREATED)
def generate_report(
    inspection_id: str,
    payload: ReportGenerateRequest = ReportGenerateRequest(),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    insp = db.query(Inspection).filter(Inspection.id == inspection_id).first()
    if not insp:
        raise HTTPException(status_code=404, detail="Inspection not found.")

    storage = get_storage()
    eq = insp.equipment
    img = insp.images[-1] if insp.images else None
    orig_path = storage.resolve_local_path(img.storage_key) if img else None

    proc_path = None
    cand_path = None
    candidate_regions = []
    if img:
        jobs = (
            db.query(ImageProcessingJob)
            .filter(ImageProcessingJob.image_id == img.id, ImageProcessingJob.status == "completed")
            .order_by(ImageProcessingJob.created_at.desc())
            .all()
        )
        for j in jobs:
            if j.operation == "hotspot_candidates" and not cand_path:
                if j.overlay_storage_key:
                    cand_path = storage.resolve_local_path(j.overlay_storage_key)
                candidate_regions = (j.result_summary or {}).get("candidate_regions", [])
            elif j.operation != "hotspot_candidates" and not proc_path and j.output_storage_key:
                proc_path = storage.resolve_local_path(j.output_storage_key)

    features = insp.extracted_features[-1] if insp.extracted_features else None
    anomaly = insp.anomaly_results[-1] if insp.anomaly_results else None
    if anomaly and anomaly.candidate_regions and not candidate_regions:
        candidate_regions = anomaly.candidate_regions
    if anomaly and anomaly.overlay_storage_key and not cand_path:
        cand_path = storage.resolve_local_path(anomaly.overlay_storage_key)

    explain = insp.explainability_results[-1] if insp.explainability_results else None
    exp_path = (
        storage.resolve_local_path(explain.overlay_storage_key)
        if explain and explain.overlay_storage_key
        else None
    )

    comp = None
    if payload.include_comparison_id:
        comp = db.query(InspectionComparison).filter(InspectionComparison.id == payload.include_comparison_id).first()
    else:
        comp = (
            db.query(InspectionComparison)
            .filter(InspectionComparison.current_inspection_id == insp.id)
            .order_by(InspectionComparison.created_at.desc())
            .first()
        )
    diff_path = storage.resolve_local_path(comp.diff_storage_key) if comp and comp.diff_storage_key else None

    report_code = f"REP-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"
    pdf_bytes = generate_inspection_pdf(
        report_code=report_code,
        equipment={
            "asset_tag": eq.asset_tag,
            "name": eq.name,
            "category": eq.category,
            "manufacturer": eq.manufacturer,
            "model_number": eq.model_number,
            "location": eq.location,
        },
        inspection={
            "inspection_code": insp.inspection_code,
            "inspection_date": insp.inspection_date.isoformat(),
            "processing_status": insp.processing_status,
            "anomaly_status": insp.anomaly_status,
            "review_status": insp.review_status,
            "camera_device": insp.camera_device,
            "operating_state": insp.operating_state,
            "environmental_conditions": insp.environmental_conditions,
            "notes": insp.notes,
        },
        image_meta=(
            {
                "original_filename": img.original_filename,
                "width": img.width,
                "height": img.height,
                "image_format": img.image_format,
                "data_kind": img.data_kind,
                "has_radiometric_data": img.has_radiometric_data,
            }
            if img
            else None
        ),
        original_image_path=orig_path,
        processed_image_path=proc_path,
        candidate_overlay_path=cand_path,
        explain_overlay_path=exp_path,
        comparison_diff_path=diff_path,
        candidate_regions=candidate_regions,
        features=(
            {
                "statistical_features": features.statistical_features,
                "texture_features": features.texture_features,
                "spatial_features": features.spatial_features,
            }
            if features
            else None
        ),
        anomaly=(
            {
                "model_name": anomaly.model_name,
                "model_version_str": anomaly.model_version_str,
                "method": anomaly.method,
                "anomaly_score": anomaly.anomaly_score,
                "threshold": anomaly.threshold,
                "is_flagged": anomaly.is_flagged,
                "predicted_label": anomaly.predicted_label,
                "inference_time_ms": anomaly.inference_time_ms,
                "score_interpretation": anomaly.score_interpretation,
            }
            if anomaly
            else None
        ),
        explainability=(
            {
                "method": explain.method,
                "model_used": explain.model_used,
                "model_version_str": explain.model_version_str,
                "output_summary": explain.output_summary,
                "feature_attributions": explain.feature_attributions,
                "limitations": explain.limitations,
            }
            if explain
            else None
        ),
        comparison=(
            {
                "alignment_status": comp.alignment_status,
                "registration_quality": comp.registration_quality,
                "diff_statistics": comp.diff_statistics,
                "comparability_warnings": comp.comparability_warnings,
            }
            if comp
            else None
        ),
        reviews=[
            {
                "date": rv.created_at.isoformat(),
                "reviewer": rv.reviewer.full_name if rv.reviewer else "Engineer",
                "status": rv.status,
                "notes": rv.notes,
            }
            for rv in insp.reviews
        ],
    )

    storage_key = storage.save_bytes("reports", f"{report_code}.pdf", pdf_bytes)
    model_summary = f"{anomaly.model_name} v{anomaly.model_version_str}" if anomaly else "No model run"
    rep = InspectionReport(
        report_code=report_code,
        inspection_id=insp.id,
        storage_key=storage_key,
        file_size_bytes=len(pdf_bytes),
        model_version_summary=model_summary,
        generated_by_id=current_user.id,
        include_comparison_id=comp.id if comp else None,
    )
    db.add(rep)
    db.commit()
    db.refresh(rep)
    return _to_out(rep)


@router.get("/{report_id}/download")
def download_report(
    report_id: str,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rep = db.query(InspectionReport).filter(InspectionReport.id == report_id).first()
    if not rep:
        raise HTTPException(status_code=404, detail="Report not found.")
    path = get_storage().resolve_local_path(rep.storage_key)
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Stored PDF report file is missing.")
    return FileResponse(path, media_type="application/pdf", filename=f"{rep.report_code}.pdf")
