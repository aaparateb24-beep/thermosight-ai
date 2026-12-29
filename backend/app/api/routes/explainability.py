from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.storage import get_storage
from app.database.session import get_db
from app.explainability.explainer import explain_prediction
from app.models.entities import ExplainabilityResult, Inspection, ModelVersion, User
from app.schemas.schemas import ExplainRequest, ExplainabilityOut

router = APIRouter(prefix="/explainability", tags=["Explainable AI"])


def _to_out(er: ExplainabilityResult) -> ExplainabilityOut:
    return ExplainabilityOut(
        id=er.id,
        inspection_id=er.inspection_id,
        image_id=er.image_id,
        model_version_id=er.model_version_id,
        method=er.method,
        model_used=er.model_used,
        model_version_str=er.model_version_str,
        target_label=er.target_label,
        output_summary=er.output_summary,
        has_heatmap=bool(er.heatmap_storage_key),
        has_overlay=bool(er.overlay_storage_key),
        feature_attributions=er.feature_attributions,
        limitations=er.limitations,
        created_at=er.created_at,
    )


@router.post("/generate/{inspection_id}", response_model=ExplainabilityOut, status_code=status.HTTP_201_CREATED)
@router.post("/gradcam/{inspection_id}", response_model=ExplainabilityOut, status_code=status.HTTP_201_CREATED)
def generate_explanation(
    inspection_id: str,
    payload: ExplainRequest,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    insp = db.query(Inspection).filter(Inspection.id == inspection_id).first()
    if not insp:
        raise HTTPException(status_code=404, detail="Inspection not found.")
    if not insp.images:
        raise HTTPException(status_code=400, detail="Inspection has no uploaded thermal image.")
    img = insp.images[-1]

    mv_id = payload.model_version_id
    if not mv_id and insp.anomaly_results:
        mv_id = insp.anomaly_results[-1].model_version_id
    if not mv_id:
        raise HTTPException(
            status_code=400,
            detail="Select a trained model version to generate an explanation.",
        )

    mv = db.query(ModelVersion).filter(ModelVersion.id == mv_id).first()
    if not mv or not mv.is_trained or not mv.artifact_storage_key:
        raise HTTPException(status_code=400, detail="Selected model version is not trained.")

    storage = get_storage()
    img_path = storage.resolve_local_path(img.storage_key)
    art_path = storage.resolve_local_path(mv.artifact_storage_key)
    if not art_path.is_file():
        raise HTTPException(status_code=404, detail="Model artifact file is missing.")

    exp = explain_prediction(
        artifact_path=art_path,
        model_type=mv.model.model_type,
        model_name=mv.model.name,
        model_version_str=mv.version,
        image_path=img_path,
    )

    hm_key = (
        storage.save_bytes("explainability", "heatmap.png", exp["heatmap_bytes"])
        if exp.get("heatmap_bytes")
        else None
    )
    ov_key = (
        storage.save_bytes("explainability", "overlay.png", exp["overlay_bytes"])
        if exp.get("overlay_bytes")
        else None
    )

    record = ExplainabilityResult(
        inspection_id=insp.id,
        image_id=img.id,
        model_version_id=mv.id,
        method=exp["method"],
        model_used=exp["model_used"],
        model_version_str=exp["model_version_str"],
        target_label=exp["target_label"],
        output_summary=exp["output_summary"],
        heatmap_storage_key=hm_key,
        overlay_storage_key=ov_key,
        feature_attributions=exp["feature_attributions"],
        limitations=exp["limitations"],
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return _to_out(record)


@router.get("/{inspection_id}", response_model=List[ExplainabilityOut])
def get_explanations(
    inspection_id: str,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(ExplainabilityResult)
        .filter(ExplainabilityResult.inspection_id == inspection_id)
        .order_by(ExplainabilityResult.created_at.desc())
        .all()
    )
    return [_to_out(r) for r in rows]


@router.get("/artifact/{result_id}/{kind}")
def get_explanation_image(
    result_id: str,
    kind: str,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    er = db.query(ExplainabilityResult).filter(ExplainabilityResult.id == result_id).first()
    if not er:
        raise HTTPException(status_code=404, detail="Explainability result not found.")
    key = er.heatmap_storage_key if kind == "heatmap" else er.overlay_storage_key
    if not key:
        raise HTTPException(status_code=404, detail=f"No {kind} image available for this explanation.")
    path = get_storage().resolve_local_path(key)
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Stored explanation file missing.")
    return FileResponse(path, media_type="image/png", filename=f"{er.method}_{kind}.png")
