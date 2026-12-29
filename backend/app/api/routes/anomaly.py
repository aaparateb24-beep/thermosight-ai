from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.storage import get_storage
from app.cv.processing import apply_operation
from app.database.session import get_db
from app.ml.trainer import predict_on_image
from app.models.entities import AnomalyResult, Inspection, ModelVersion, ThermalImage, User
from app.schemas.schemas import AnomalyAnalyzeRequest, AnomalyResultOut

router = APIRouter(prefix="/anomaly", tags=["Anomaly Detection"])


def _to_out(ar: AnomalyResult) -> AnomalyResultOut:
    return AnomalyResultOut(
        id=ar.id,
        inspection_id=ar.inspection_id,
        image_id=ar.image_id,
        model_version_id=ar.model_version_id,
        model_name=ar.model_name,
        model_version_str=ar.model_version_str,
        method=ar.method,
        anomaly_score=ar.anomaly_score,
        threshold=ar.threshold,
        is_flagged=ar.is_flagged,
        predicted_label=ar.predicted_label,
        class_probabilities=ar.class_probabilities,
        candidate_regions=ar.candidate_regions,
        score_interpretation=ar.score_interpretation,
        inference_time_ms=ar.inference_time_ms,
        has_overlay=bool(ar.overlay_storage_key),
        created_at=ar.created_at,
    )


@router.post("/analyze/{image_id}", response_model=AnomalyResultOut, status_code=status.HTTP_201_CREATED)
def analyze_image(
    image_id: str,
    payload: AnomalyAnalyzeRequest,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    img = db.query(ThermalImage).filter(ThermalImage.id == image_id).first()
    if not img:
        raise HTTPException(status_code=404, detail="Thermal image not found.")
    storage = get_storage()
    img_path = storage.resolve_local_path(img.storage_key)

    candidate_regions = None
    overlay_key = None
    if payload.include_candidate_regions:
        hs = apply_operation(
            img_path,
            "hotspot_candidates",
            {"method": "percentile", "percentile": payload.region_percentile, "min_area": 60},
        )
        candidate_regions = hs["result_summary"].get("candidate_regions", [])
        if hs.get("overlay_bytes"):
            overlay_key = storage.save_bytes("processed", "anomaly_overlay.png", hs["overlay_bytes"])

    # If a trained model version is provided, use it; otherwise run explicit baseline intensity screening
    if payload.model_version_id:
        mv = db.query(ModelVersion).filter(ModelVersion.id == payload.model_version_id).first()
        if not mv or not mv.is_trained or not mv.artifact_storage_key:
            raise HTTPException(status_code=400, detail="Selected model is not trained.")
        art_path = storage.resolve_local_path(mv.artifact_storage_key)
        pred = predict_on_image(art_path, mv.model.model_type, img_path, payload.threshold)
        model_name = mv.model.name
        model_ver = mv.version
        method = mv.model.model_type
        mv_id = mv.id
    else:
        # Honest fallback: baseline spatial high-intensity percentile z-score screening (NOT a trained ML model)
        top_z = max((r.get("relative_z_score", 0.0) for r in (candidate_regions or [])), default=0.0)
        threshold = float(payload.threshold) if payload.threshold is not None else 2.2
        pred = {
            "anomaly_score": round(float(top_z), 4),
            "threshold": round(threshold, 4),
            "is_flagged": bool(top_z >= threshold and len(candidate_regions or []) > 0),
            "predicted_label": "candidate_region_flagged" if (top_z >= threshold and candidate_regions) else "within_baseline_intensity",
            "class_probabilities": None,
            "inference_time_ms": None,
            "score_interpretation": (
                "Baseline image-intensity z-score screening (NO trained ML model selected). "
                "Measures maximum relative z-score among high-intensity candidate regions (0-255 scale). "
                "NOT a fault probability or certified diagnosis."
            ),
        }
        model_name = "Baseline Intensity Screener (Untrained Rule)"
        model_ver = "rule-1.0"
        method = "intensity_zscore_baseline"
        mv_id = None

    ar = AnomalyResult(
        inspection_id=img.inspection_id,
        image_id=img.id,
        model_version_id=mv_id,
        model_name=model_name,
        model_version_str=model_ver,
        method=method,
        anomaly_score=pred["anomaly_score"],
        threshold=pred["threshold"],
        is_flagged=pred["is_flagged"],
        predicted_label=pred["predicted_label"],
        class_probabilities=pred["class_probabilities"],
        candidate_regions=candidate_regions,
        score_interpretation=pred["score_interpretation"],
        inference_time_ms=pred["inference_time_ms"],
        overlay_storage_key=overlay_key,
    )
    insp = db.query(Inspection).filter(Inspection.id == img.inspection_id).first()
    if insp:
        insp.anomaly_status = "anomaly_flagged" if pred["is_flagged"] else "no_anomaly_flagged"
    db.add(ar)
    db.commit()
    db.refresh(ar)
    return _to_out(ar)


@router.get("/{inspection_id}", response_model=List[AnomalyResultOut])
def get_anomaly_results(
    inspection_id: str,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(AnomalyResult)
        .filter(AnomalyResult.inspection_id == inspection_id)
        .order_by(AnomalyResult.created_at.desc())
        .all()
    )
    return [_to_out(r) for r in rows]


@router.get("/result/{result_id}/overlay")
def get_anomaly_overlay(
    result_id: str,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ar = db.query(AnomalyResult).filter(AnomalyResult.id == result_id).first()
    if not ar or not ar.overlay_storage_key:
        raise HTTPException(status_code=404, detail="Overlay image not available.")
    path = get_storage().resolve_local_path(ar.overlay_storage_key)
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Overlay file missing.")
    return FileResponse(path, media_type="image/png")
