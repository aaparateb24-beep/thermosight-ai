import re
import uuid
from typing import List
import pandas as pd
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.storage import get_storage
from app.database.session import get_db
from app.ml.datasets import (
    extract_zip_safely,
    generate_synthetic_demo_dataset,
    inspect_dataset_directory,
)
from app.models.entities import Dataset, User
from app.schemas.schemas import DatasetOut, DemoDatasetCreate

router = APIRouter(prefix="/datasets", tags=["Datasets"])


@router.get("", response_model=List[DatasetOut])
def list_datasets(
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return [DatasetOut.model_validate(d) for d in db.query(Dataset).order_by(Dataset.created_at.desc()).all()]


@router.post("/upload", response_model=DatasetOut, status_code=status.HTTP_201_CREATED)
async def upload_dataset_zip(
    name: str = Form(...),
    version: str = Form(default="1.0.0"),
    source: str = Form(...),
    license_info: str = Form(...),
    description: str = Form(default=""),
    intended_purpose: str = Form(default=""),
    is_synthetic: bool = Form(default=False),
    has_radiometric_temp: bool = Form(default=False),
    limitations: str = Form(default=""),
    archive: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not (archive.filename or "").lower().endswith(".zip"):
        raise HTTPException(status_code=400, detail="Dataset upload must be a .zip archive.")

    existing = db.query(Dataset).filter(Dataset.name == name.strip(), Dataset.version == version.strip()).first()
    if existing:
        raise HTTPException(status_code=409, detail="Dataset with this name and version already exists.")

    slug = re.sub(r"[^a-zA-Z0-9_-]", "_", name.strip())[:40]
    rel_dir = f"datasets/{slug}_{uuid.uuid4().hex[:8]}"
    storage = get_storage()
    dest_dir = storage.resolve_local_path(rel_dir)

    raw = await archive.read()
    try:
        extract_zip_safely(raw, dest_dir)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Failed to extract dataset archive: {exc}") from exc

    manifest_key = None
    manifest_df = None
    for candidate in dest_dir.rglob("manifest.csv"):
        manifest_key = candidate.relative_to(dest_dir).as_posix()
        manifest_df = pd.read_csv(candidate)
        break

    stats = inspect_dataset_directory(dest_dir, manifest_df)
    if stats["num_images"] == 0:
        raise HTTPException(status_code=400, detail="Zip archive contained no valid PNG/JPG/TIFF images.")

    ds = Dataset(
        name=name.strip(),
        version=version.strip(),
        description=description or None,
        source=source.strip(),
        license_info=license_info.strip(),
        intended_purpose=intended_purpose or None,
        is_synthetic=is_synthetic,
        has_radiometric_temp=has_radiometric_temp,
        storage_dir=rel_dir,
        manifest_key=manifest_key,
        num_images=stats["num_images"],
        class_distribution=stats["class_distribution"],
        dimension_summary=stats["dimension_summary"],
        quality_report=stats["quality_report"],
        split_strategy="group_aware" if stats["quality_report"]["has_group_identifier"] else "stratified_or_random",
        limitations=limitations or None,
        created_by_id=current_user.id,
    )
    db.add(ds)
    db.commit()
    db.refresh(ds)
    return DatasetOut.model_validate(ds)


@router.post("/generate-demo", response_model=DatasetOut, status_code=status.HTTP_201_CREATED)
def create_synthetic_demo_dataset(
    payload: DemoDatasetCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Explicitly generate a clearly labeled synthetic demo dataset for pipeline verification."""
    existing = db.query(Dataset).filter(Dataset.name == payload.name, Dataset.version == payload.version).first()
    if existing:
        return DatasetOut.model_validate(existing)

    rel_dir = f"datasets/synthetic_demo_{uuid.uuid4().hex[:8]}"
    dest_dir = get_storage().resolve_local_path(rel_dir)
    stats = generate_synthetic_demo_dataset(dest_dir, samples_per_class=payload.samples_per_class)

    ds = Dataset(
        name=payload.name,
        version=payload.version,
        description=(
            "Programmatically generated SYNTHETIC motor-pattern demonstration dataset "
            "containing two classes: nominal_pattern and elevated_region_pattern, with 3 images per simulated asset "
            "for group-aware train/test splitting."
        ),
        source="ThermoSight AI Internal Synthetic Demo Generator (seed=42)",
        license_info="Internal Demo / Research Pipeline Verification Only — NOT Real Industrial Data",
        intended_purpose="End-to-end verification of feature extraction, ML training, evaluation, and explainability pipelines.",
        is_synthetic=True,
        has_radiometric_temp=False,
        storage_dir=rel_dir,
        manifest_key=stats["manifest_path"],
        num_images=stats["num_images"],
        class_distribution=stats["class_distribution"],
        dimension_summary=stats["dimension_summary"],
        quality_report=stats["quality_report"],
        split_strategy="group_aware",
        limitations=(
            "SYNTHETIC DATA ONLY: Metrics computed on this dataset validate software execution, "
            "NOT real-world industrial fault detection accuracy. No physical temperature calibration exists."
        ),
        created_by_id=current_user.id,
    )
    db.add(ds)
    db.commit()
    db.refresh(ds)
    return DatasetOut.model_validate(ds)


@router.get("/{dataset_id}", response_model=DatasetOut)
def get_dataset(
    dataset_id: str,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ds = db.query(Dataset).filter(Dataset.id == dataset_id).first()
    if not ds:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    return DatasetOut.model_validate(ds)
