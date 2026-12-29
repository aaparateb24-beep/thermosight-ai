from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.storage import get_storage
from app.cv.processing import apply_operation
from app.database.session import get_db
from app.models.entities import ImageProcessingJob, Inspection, ThermalImage, User
from app.schemas.schemas import ProcessingJobOut, ProcessingRequest

router = APIRouter(prefix="/processing", tags=["Image Processing Lab"])


def _to_out(job: ImageProcessingJob) -> ProcessingJobOut:
    return ProcessingJobOut(
        id=job.id,
        image_id=job.image_id,
        operation=job.operation,
        parameters=job.parameters or {},
        status=job.status,
        has_output=bool(job.output_storage_key),
        has_overlay=bool(job.overlay_storage_key),
        result_summary=job.result_summary,
        error_message=job.error_message,
        duration_ms=job.duration_ms,
        created_at=job.created_at,
    )


@router.post("/{image_id}", response_model=ProcessingJobOut, status_code=status.HTTP_201_CREATED)
def run_processing(
    image_id: str,
    payload: ProcessingRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    img = db.query(ThermalImage).filter(ThermalImage.id == image_id).first()
    if not img:
        raise HTTPException(status_code=404, detail="Thermal image not found.")
    storage = get_storage()
    src_path = storage.resolve_local_path(img.storage_key)
    if not src_path.is_file():
        raise HTTPException(status_code=404, detail="Source image file missing from storage.")

    job = ImageProcessingJob(
        image_id=img.id,
        operation=payload.operation,
        parameters=payload.parameters,
        status="running",
        created_by_id=current_user.id,
    )
    db.add(job)
    db.commit()
    db.refresh(job)

    try:
        res = apply_operation(src_path, payload.operation, payload.parameters)
        out_key = storage.save_bytes("processed", f"{payload.operation}.png", res["processed_bytes"])
        ov_key = (
            storage.save_bytes("processed", f"{payload.operation}_overlay.png", res["overlay_bytes"])
            if res.get("overlay_bytes")
            else None
        )
        job.output_storage_key = out_key
        job.overlay_storage_key = ov_key
        job.result_summary = res["result_summary"]
        job.duration_ms = res["duration_ms"]
        job.status = "completed"
        insp = db.query(Inspection).filter(Inspection.id == img.inspection_id).first()
        if insp and insp.processing_status in ("uploaded", "pending_upload"):
            insp.processing_status = "completed"
    except Exception as exc:
        job.status = "failed"
        job.error_message = str(exc)
        insp = db.query(Inspection).filter(Inspection.id == img.inspection_id).first()
        if insp:
            insp.processing_status = "failed"

    db.commit()
    db.refresh(job)
    if job.status == "failed":
        raise HTTPException(status_code=400, detail=job.error_message or "Image processing failed.")
    return _to_out(job)


@router.get("/image/{image_id}/history", response_model=List[ProcessingJobOut])
def get_image_processing_history(
    image_id: str,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    jobs = (
        db.query(ImageProcessingJob)
        .filter(ImageProcessingJob.image_id == image_id)
        .order_by(ImageProcessingJob.created_at.desc())
        .limit(50)
        .all()
    )
    return [_to_out(j) for j in jobs]


@router.get("/{job_id}", response_model=ProcessingJobOut)
def get_job(
    job_id: str,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    job = db.query(ImageProcessingJob).filter(ImageProcessingJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Processing job not found.")
    return _to_out(job)


@router.get("/{job_id}/results")
def get_job_results(
    job_id: str,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    job = db.query(ImageProcessingJob).filter(ImageProcessingJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Processing job not found.")
    return job.result_summary or {}


@router.get("/{job_id}/output")
def get_job_output_image(
    job_id: str,
    variant: str = "processed",
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    job = db.query(ImageProcessingJob).filter(ImageProcessingJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Processing job not found.")
    key = job.overlay_storage_key if variant == "overlay" and job.overlay_storage_key else job.output_storage_key
    if not key:
        raise HTTPException(status_code=404, detail="No output image available for this job.")
    path = get_storage().resolve_local_path(key)
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Output file missing.")
    return FileResponse(path, media_type="image/png", filename=f"{job.operation}_{job.id[:8]}.png")
