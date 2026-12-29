import csv
import io
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.storage import get_storage
from app.database.session import get_db
from app.ml.features import extract_features_from_path
from app.models.entities import ExtractedFeature, ThermalImage, User
from app.schemas.schemas import ExtractedFeatureOut

router = APIRouter(prefix="/features", tags=["Feature Extraction"])


@router.post("/extract/{image_id}", response_model=ExtractedFeatureOut, status_code=status.HTTP_201_CREATED)
def extract_features(
    image_id: str,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    img = db.query(ThermalImage).filter(ThermalImage.id == image_id).first()
    if not img:
        raise HTTPException(status_code=404, detail="Thermal image not found.")
    path = get_storage().resolve_local_path(img.storage_key)
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Stored image file missing.")

    res = extract_features_from_path(path)
    record = ExtractedFeature(
        inspection_id=img.inspection_id,
        image_id=img.id,
        statistical_features=res["statistical_features"],
        texture_features=res["texture_features"],
        spatial_features=res["spatial_features"],
        flat_vector=res["flat_vector"],
        histogram_bins=res["histogram_bins"],
        notes="Pixel-intensity features (0-255 scale). Not calibrated physical temperature values.",
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return ExtractedFeatureOut.model_validate(record)


@router.get("/all/export")
def export_all_features_csv(
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    records = db.query(ExtractedFeature).order_by(ExtractedFeature.created_at.desc()).all()
    if not records:
        raise HTTPException(status_code=404, detail="No extracted feature records available to export.")

    all_keys = sorted(set(k for r in records for k in (r.flat_vector or {}).keys()))
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["feature_id", "inspection_id", "image_id", "created_at"] + all_keys)
    for r in records:
        vec = r.flat_vector or {}
        writer.writerow([r.id, r.inspection_id, r.image_id, r.created_at.isoformat()] + [vec.get(k, "") for k in all_keys])
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=thermosight_features.csv"},
    )


@router.get("/all", response_model=List[ExtractedFeatureOut])
def list_all_features(
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = db.query(ExtractedFeature).order_by(ExtractedFeature.created_at.desc()).limit(100).all()
    return [ExtractedFeatureOut.model_validate(r) for r in rows]


@router.get("/{inspection_id}", response_model=List[ExtractedFeatureOut])
def get_features_for_inspection(
    inspection_id: str,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(ExtractedFeature)
        .filter(ExtractedFeature.inspection_id == inspection_id)
        .order_by(ExtractedFeature.created_at.desc())
        .all()
    )
    return [ExtractedFeatureOut.model_validate(r) for r in rows]
