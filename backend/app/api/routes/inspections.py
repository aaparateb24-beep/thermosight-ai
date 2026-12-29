import uuid
from datetime import datetime, timezone
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.entities import EngineerReview, Equipment, Inspection, User
from app.schemas.schemas import (
    InspectionCreate,
    InspectionOut,
    InspectionUpdate,
    ReviewCreate,
    ReviewOut,
    ThermalImageOut,
)

router = APIRouter(prefix="/inspections", tags=["Inspections"])


def _to_out(insp: Inspection) -> InspectionOut:
    imgs = [ThermalImageOut.model_validate(im) for im in insp.images]
    return InspectionOut(
        id=insp.id,
        inspection_code=insp.inspection_code,
        equipment_id=insp.equipment_id,
        equipment_name=insp.equipment.name if insp.equipment else None,
        equipment_asset_tag=insp.equipment.asset_tag if insp.equipment else None,
        engineer_id=insp.engineer_id,
        engineer_name=insp.engineer.full_name if insp.engineer else None,
        inspection_date=insp.inspection_date,
        processing_status=insp.processing_status,
        anomaly_status=insp.anomaly_status,
        review_status=insp.review_status,
        camera_device=insp.camera_device,
        environmental_conditions=insp.environmental_conditions,
        operating_state=insp.operating_state,
        notes=insp.notes,
        primary_image_id=imgs[-1].id if imgs else None,
        images=imgs,
        created_at=insp.created_at,
        updated_at=insp.updated_at,
    )


@router.get("", response_model=List[InspectionOut])
def list_inspections(
    equipment_id: Optional[str] = Query(default=None),
    anomaly_status: Optional[str] = Query(default=None),
    review_status: Optional[str] = Query(default=None),
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(Inspection)
    if equipment_id:
        q = q.filter(Inspection.equipment_id == equipment_id)
    if anomaly_status and anomaly_status != "all":
        q = q.filter(Inspection.anomaly_status == anomaly_status)
    if review_status and review_status != "all":
        q = q.filter(Inspection.review_status == review_status)
    rows = q.order_by(Inspection.inspection_date.desc()).all()
    return [_to_out(r) for r in rows]


@router.post("", response_model=InspectionOut, status_code=status.HTTP_201_CREATED)
def create_inspection(
    payload: InspectionCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    eq = db.query(Equipment).filter(Equipment.id == payload.equipment_id).first()
    if not eq:
        raise HTTPException(status_code=404, detail="Equipment not found.")
    code = f"INSP-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"
    insp = Inspection(
        inspection_code=code,
        equipment_id=eq.id,
        engineer_id=current_user.id,
        inspection_date=payload.inspection_date or datetime.now(timezone.utc),
        processing_status="pending_upload",
        anomaly_status="not_analyzed",
        review_status="pending_review",
        camera_device=payload.camera_device,
        environmental_conditions=payload.environmental_conditions,
        operating_state=payload.operating_state,
        notes=payload.notes,
    )
    db.add(insp)
    db.commit()
    db.refresh(insp)
    return _to_out(insp)


@router.get("/{inspection_id}", response_model=InspectionOut)
def get_inspection(
    inspection_id: str,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    insp = db.query(Inspection).filter(Inspection.id == inspection_id).first()
    if not insp:
        raise HTTPException(status_code=404, detail="Inspection not found.")
    return _to_out(insp)


@router.put("/{inspection_id}", response_model=InspectionOut)
def update_inspection(
    inspection_id: str,
    payload: InspectionUpdate,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    insp = db.query(Inspection).filter(Inspection.id == inspection_id).first()
    if not insp:
        raise HTTPException(status_code=404, detail="Inspection not found.")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(insp, field, value)
    db.commit()
    db.refresh(insp)
    return _to_out(insp)


@router.get("/{inspection_id}/reviews", response_model=List[ReviewOut])
def list_reviews(
    inspection_id: str,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    reviews = (
        db.query(EngineerReview)
        .filter(EngineerReview.inspection_id == inspection_id)
        .order_by(EngineerReview.created_at.desc())
        .all()
    )
    return [
        ReviewOut(
            id=r.id,
            inspection_id=r.inspection_id,
            reviewer_id=r.reviewer_id,
            reviewer_name=r.reviewer.full_name if r.reviewer else None,
            status=r.status,
            notes=r.notes,
            created_at=r.created_at,
        )
        for r in reviews
    ]


@router.post("/{inspection_id}/reviews", response_model=ReviewOut, status_code=status.HTTP_201_CREATED)
def add_review(
    inspection_id: str,
    payload: ReviewCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    insp = db.query(Inspection).filter(Inspection.id == inspection_id).first()
    if not insp:
        raise HTTPException(status_code=404, detail="Inspection not found.")
    review = EngineerReview(
        inspection_id=insp.id,
        reviewer_id=current_user.id,
        status=payload.status,
        notes=payload.notes.strip(),
    )
    insp.review_status = payload.status
    db.add(review)
    db.commit()
    db.refresh(review)
    return ReviewOut(
        id=review.id,
        inspection_id=review.inspection_id,
        reviewer_id=review.reviewer_id,
        reviewer_name=current_user.full_name,
        status=review.status,
        notes=review.notes,
        created_at=review.created_at,
    )
