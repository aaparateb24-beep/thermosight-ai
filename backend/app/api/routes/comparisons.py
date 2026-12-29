from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.storage import get_storage
from app.cv.registration import compare_inspection_images
from app.database.session import get_db
from app.ml.features import extract_features_from_path
from app.models.entities import Inspection, InspectionComparison, User
from app.schemas.schemas import ComparisonCreate, ComparisonOut

router = APIRouter(prefix="/comparisons", tags=["Historical Comparison"])


def _to_out(c: InspectionComparison) -> ComparisonOut:
    return ComparisonOut(
        id=c.id,
        equipment_id=c.equipment_id,
        previous_inspection_id=c.previous_inspection_id,
        current_inspection_id=c.current_inspection_id,
        previous_image_id=c.previous_image_id,
        current_image_id=c.current_image_id,
        alignment_status=c.alignment_status,
        registration_quality=c.registration_quality,
        diff_statistics=c.diff_statistics or {},
        feature_deltas=c.feature_deltas or {},
        anomaly_delta=c.anomaly_delta,
        comparability_warnings=c.comparability_warnings or [],
        has_diff=bool(c.diff_storage_key),
        has_overlay=bool(c.overlay_storage_key),
        created_at=c.created_at,
    )


@router.get("", response_model=List[ComparisonOut])
def list_comparisons(
    equipment_id: str | None = None,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(InspectionComparison)
    if equipment_id:
        q = q.filter(InspectionComparison.equipment_id == equipment_id)
    return [_to_out(c) for c in q.order_by(InspectionComparison.created_at.desc()).all()]


@router.post("", response_model=ComparisonOut, status_code=status.HTTP_201_CREATED)
def create_comparison(
    payload: ComparisonCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.previous_inspection_id == payload.current_inspection_id:
        raise HTTPException(status_code=400, detail="Select two different inspections to compare.")
    prev = db.query(Inspection).filter(Inspection.id == payload.previous_inspection_id).first()
    curr = db.query(Inspection).filter(Inspection.id == payload.current_inspection_id).first()
    if not prev or not curr:
        raise HTTPException(status_code=404, detail="One or both inspections were not found.")
    if not prev.images or not curr.images:
        raise HTTPException(status_code=400, detail="Both inspections must have an uploaded thermal image.")

    prev_img = prev.images[-1]
    curr_img = curr.images[-1]
    storage = get_storage()
    prev_path = storage.resolve_local_path(prev_img.storage_key)
    curr_path = storage.resolve_local_path(curr_img.storage_key)

    res = compare_inspection_images(
        prev_path,
        curr_path,
        prev_meta={
            "camera_device": prev.camera_device,
            "operating_state": prev.operating_state,
            "environmental_conditions": prev.environmental_conditions,
            "has_radiometric_data": prev_img.has_radiometric_data,
        },
        curr_meta={
            "camera_device": curr.camera_device,
            "operating_state": curr.operating_state,
            "environmental_conditions": curr.environmental_conditions,
            "has_radiometric_data": curr_img.has_radiometric_data,
        },
    )

    # Feature delta calculation
    prev_fv = prev.extracted_features[-1].flat_vector if prev.extracted_features else extract_features_from_path(prev_path)["flat_vector"]
    curr_fv = curr.extracted_features[-1].flat_vector if curr.extracted_features else extract_features_from_path(curr_path)["flat_vector"]
    feature_deltas = {}
    for k in sorted(set(prev_fv.keys()) & set(curr_fv.keys())):
        pv, cv_ = float(prev_fv[k]), float(curr_fv[k])
        feature_deltas[k] = {"previous": round(pv, 4), "current": round(cv_, 4), "delta": round(cv_ - pv, 4)}

    anomaly_delta = None
    if prev.anomaly_results and curr.anomaly_results:
        pa, ca = prev.anomaly_results[-1], curr.anomaly_results[-1]
        comparable = pa.model_name == ca.model_name and pa.model_version_str == ca.model_version_str
        anomaly_delta = {
            "previous_score": pa.anomaly_score,
            "current_score": ca.anomaly_score,
            "delta": round(ca.anomaly_score - pa.anomaly_score, 5) if comparable else None,
            "same_model_version": comparable,
            "note": (
                "Same model version used."
                if comparable
                else f"Different models used ({pa.model_name} v{pa.model_version_str} vs {ca.model_name} v{ca.model_version_str}); raw delta is not directly comparable."
            ),
        }

    diff_key = storage.save_bytes("comparisons", "diff.png", res["diff_bytes"])
    ov_key = storage.save_bytes("comparisons", "overlay.png", res["overlay_bytes"])

    comp = InspectionComparison(
        equipment_id=payload.equipment_id,
        previous_inspection_id=prev.id,
        current_inspection_id=curr.id,
        previous_image_id=prev_img.id,
        current_image_id=curr_img.id,
        alignment_status=res["alignment_status"],
        registration_quality=res["registration_quality"],
        diff_storage_key=diff_key,
        overlay_storage_key=ov_key,
        diff_statistics=res["diff_statistics"],
        feature_deltas=feature_deltas,
        anomaly_delta=anomaly_delta,
        comparability_warnings=res["comparability_warnings"],
        created_by_id=current_user.id,
    )
    db.add(comp)
    db.commit()
    db.refresh(comp)
    return _to_out(comp)


@router.get("/{comp_id}", response_model=ComparisonOut)
def get_comparison(
    comp_id: str,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    comp = db.query(InspectionComparison).filter(InspectionComparison.id == comp_id).first()
    if not comp:
        raise HTTPException(status_code=404, detail="Comparison not found.")
    return _to_out(comp)


@router.get("/{comp_id}/image/{kind}")
def get_comparison_image(
    comp_id: str,
    kind: str,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    comp = db.query(InspectionComparison).filter(InspectionComparison.id == comp_id).first()
    if not comp:
        raise HTTPException(status_code=404, detail="Comparison not found.")
    key = comp.diff_storage_key if kind == "diff" else comp.overlay_storage_key
    if not key:
        raise HTTPException(status_code=404, detail="Comparison image not available.")
    path = get_storage().resolve_local_path(key)
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Stored comparison image missing.")
    return FileResponse(path, media_type="image/png")
