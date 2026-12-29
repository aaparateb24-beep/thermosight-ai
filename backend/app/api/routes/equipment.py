from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.entities import Equipment, Inspection, InspectionReport, User
from app.schemas.schemas import EquipmentCreate, EquipmentOut, EquipmentUpdate

router = APIRouter(prefix="/equipment", tags=["Equipment"])


def _to_out(eq: Equipment) -> EquipmentOut:
    insp_sorted = sorted(eq.inspections, key=lambda x: x.inspection_date, reverse=True)
    return EquipmentOut(
        id=eq.id,
        asset_tag=eq.asset_tag,
        name=eq.name,
        category=eq.category,
        manufacturer=eq.manufacturer,
        model_number=eq.model_number,
        location=eq.location,
        installation_date=eq.installation_date,
        inspection_frequency=eq.inspection_frequency,
        description=eq.description,
        notes=eq.notes,
        assigned_engineer_id=eq.assigned_engineer_id,
        assigned_engineer_name=eq.assigned_engineer.full_name if eq.assigned_engineer else None,
        inspection_count=len(insp_sorted),
        latest_anomaly_status=insp_sorted[0].anomaly_status if insp_sorted else None,
        created_at=eq.created_at,
        updated_at=eq.updated_at,
    )


@router.get("", response_model=List[EquipmentOut])
def list_equipment(
    search: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    location: Optional[str] = Query(default=None),
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(Equipment)
    if category and category != "all":
        q = q.filter(Equipment.category == category)
    if location:
        q = q.filter(Equipment.location.ilike(f"%{location}%"))
    if search:
        pattern = f"%{search}%"
        q = q.filter(
            (Equipment.name.ilike(pattern))
            | (Equipment.asset_tag.ilike(pattern))
            | (Equipment.location.ilike(pattern))
            | (Equipment.manufacturer.ilike(pattern))
        )
    items = q.order_by(Equipment.created_at.desc()).all()
    return [_to_out(eq) for eq in items]


@router.post("", response_model=EquipmentOut, status_code=status.HTTP_201_CREATED)
def create_equipment(
    payload: EquipmentCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    existing = db.query(Equipment).filter(Equipment.asset_tag == payload.asset_tag.strip()).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Equipment with asset tag '{payload.asset_tag}' already exists.",
        )
    eq = Equipment(
        asset_tag=payload.asset_tag.strip(),
        name=payload.name.strip(),
        category=payload.category,
        manufacturer=payload.manufacturer,
        model_number=payload.model_number,
        location=payload.location.strip(),
        installation_date=payload.installation_date,
        inspection_frequency=payload.inspection_frequency,
        description=payload.description,
        notes=payload.notes,
        assigned_engineer_id=payload.assigned_engineer_id or current_user.id,
    )
    db.add(eq)
    db.commit()
    db.refresh(eq)
    return _to_out(eq)


@router.get("/{equipment_id}", response_model=EquipmentOut)
def get_equipment(
    equipment_id: str,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    eq = db.query(Equipment).filter(Equipment.id == equipment_id).first()
    if not eq:
        raise HTTPException(status_code=404, detail="Equipment not found.")
    return _to_out(eq)


@router.get("/{equipment_id}/details")
def get_equipment_details(
    equipment_id: str,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    eq = db.query(Equipment).filter(Equipment.id == equipment_id).first()
    if not eq:
        raise HTTPException(status_code=404, detail="Equipment not found.")
    inspections = (
        db.query(Inspection)
        .filter(Inspection.equipment_id == eq.id)
        .order_by(Inspection.inspection_date.desc())
        .all()
    )
    insp_list = []
    trend = []
    images = []
    reports = []
    for insp in inspections:
        latest_anom = insp.anomaly_results[-1] if insp.anomaly_results else None
        primary_img = insp.images[-1] if insp.images else None
        insp_list.append(
            {
                "id": insp.id,
                "inspection_code": insp.inspection_code,
                "inspection_date": insp.inspection_date.isoformat(),
                "processing_status": insp.processing_status,
                "anomaly_status": insp.anomaly_status,
                "review_status": insp.review_status,
                "engineer_name": insp.engineer.full_name if insp.engineer else None,
                "primary_image_id": primary_img.id if primary_img else None,
                "anomaly_score": latest_anom.anomaly_score if latest_anom else None,
            }
        )
        if latest_anom:
            trend.append(
                {
                    "date": insp.inspection_date.strftime("%Y-%m-%d"),
                    "inspection_code": insp.inspection_code,
                    "anomaly_score": latest_anom.anomaly_score,
                    "threshold": latest_anom.threshold,
                }
            )
        for im in insp.images:
            images.append(
                {
                    "id": im.id,
                    "inspection_id": insp.id,
                    "inspection_code": insp.inspection_code,
                    "original_filename": im.original_filename,
                    "width": im.width,
                    "height": im.height,
                    "data_kind": im.data_kind,
                    "created_at": im.created_at.isoformat(),
                }
            )
        for rep in (
            db.query(InspectionReport)
            .filter(InspectionReport.inspection_id == insp.id)
            .order_by(InspectionReport.created_at.desc())
            .all()
        ):
            reports.append(
                {
                    "id": rep.id,
                    "report_code": rep.report_code,
                    "inspection_id": insp.id,
                    "inspection_code": insp.inspection_code,
                    "file_size_bytes": rep.file_size_bytes,
                    "created_at": rep.created_at.isoformat(),
                }
            )

    return {
        "equipment": _to_out(eq),
        "inspections": insp_list,
        "latest_inspection": insp_list[0] if insp_list else None,
        "anomaly_trend": list(reversed(trend)),
        "images": images,
        "reports": reports,
    }


@router.put("/{equipment_id}", response_model=EquipmentOut)
def update_equipment(
    equipment_id: str,
    payload: EquipmentUpdate,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    eq = db.query(Equipment).filter(Equipment.id == equipment_id).first()
    if not eq:
        raise HTTPException(status_code=404, detail="Equipment not found.")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(eq, field, value)
    db.commit()
    db.refresh(eq)
    return _to_out(eq)


@router.delete("/{equipment_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_equipment(
    equipment_id: str,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    eq = db.query(Equipment).filter(Equipment.id == equipment_id).first()
    if not eq:
        raise HTTPException(status_code=404, detail="Equipment not found.")
    db.delete(eq)
    db.commit()
    return None
