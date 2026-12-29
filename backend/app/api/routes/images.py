from typing import List
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import settings
from app.core.storage import get_storage
from app.cv.image_io import ImageValidationError, validate_and_inspect_image
from app.database.session import get_db
from app.models.entities import Inspection, ThermalImage, User
from app.schemas.schemas import ThermalImageOut

router = APIRouter(prefix="/images", tags=["Thermal Images"])


@router.post("/upload", response_model=ThermalImageOut, status_code=status.HTTP_201_CREATED)
async def upload_image(
    inspection_id: str = Form(...),
    file: UploadFile = File(...),
    declared_synthetic: bool = Form(default=False),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    insp = db.query(Inspection).filter(Inspection.id == inspection_id).first()
    if not insp:
        raise HTTPException(status_code=404, detail="Inspection record not found.")

    raw_bytes = await file.read()
    try:
        meta = validate_and_inspect_image(
            data=raw_bytes,
            filename=file.filename or "upload.png",
            max_bytes=settings.max_upload_bytes,
            declared_synthetic=declared_synthetic,
        )
    except ImageValidationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    storage = get_storage()
    storage_key = storage.save_bytes("uploads", file.filename or "upload.png", raw_bytes)

    img = ThermalImage(
        inspection_id=insp.id,
        original_filename=(file.filename or "upload.png")[:255],
        storage_key=storage_key,
        content_type=meta["content_type"],
        file_size_bytes=meta["file_size_bytes"],
        sha256_hash=meta["sha256_hash"],
        width=meta["width"],
        height=meta["height"],
        channels=meta["channels"],
        image_format=meta["image_format"],
        data_kind=meta["data_kind"],
        has_radiometric_data=meta["has_radiometric_data"],
        exif_metadata=meta["exif_metadata"],
        thermal_metadata=meta["thermal_metadata"],
        validation_status="valid",
        uploaded_by_id=current_user.id,
    )
    insp.processing_status = "uploaded"
    db.add(img)
    db.commit()
    db.refresh(img)
    return ThermalImageOut.model_validate(img)


@router.get("", response_model=List[ThermalImageOut])
def list_images(
    inspection_id: str | None = None,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(ThermalImage)
    if inspection_id:
        q = q.filter(ThermalImage.inspection_id == inspection_id)
    return [ThermalImageOut.model_validate(i) for i in q.order_by(ThermalImage.created_at.desc()).limit(100).all()]


@router.get("/{image_id}", response_model=ThermalImageOut)
def get_image(
    image_id: str,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    img = db.query(ThermalImage).filter(ThermalImage.id == image_id).first()
    if not img:
        raise HTTPException(status_code=404, detail="Image not found.")
    return ThermalImageOut.model_validate(img)


@router.get("/{image_id}/metadata")
def get_image_metadata(
    image_id: str,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    img = db.query(ThermalImage).filter(ThermalImage.id == image_id).first()
    if not img:
        raise HTTPException(status_code=404, detail="Image not found.")
    return {
        "id": img.id,
        "original_filename": img.original_filename,
        "width": img.width,
        "height": img.height,
        "channels": img.channels,
        "format": img.image_format,
        "file_size_bytes": img.file_size_bytes,
        "data_kind": img.data_kind,
        "has_radiometric_data": img.has_radiometric_data,
        "exif_metadata": img.exif_metadata or {},
        "thermal_metadata": img.thermal_metadata or {},
        "temperature_notice": (
            "Radiometric data detected; verify calibration before engineering decisions."
            if img.has_radiometric_data
            else "Absolute temperature measurements are unavailable for this image."
        ),
    }


@router.get("/{image_id}/file")
def download_image_file(
    image_id: str,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    img = db.query(ThermalImage).filter(ThermalImage.id == image_id).first()
    if not img:
        raise HTTPException(status_code=404, detail="Image not found.")
    storage = get_storage()
    path = storage.resolve_local_path(img.storage_key)
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Stored image file is missing.")
    return FileResponse(path, media_type=img.content_type, filename=img.original_filename)
