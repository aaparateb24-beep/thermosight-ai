import threading
import uuid
from datetime import datetime, timezone
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.storage import get_storage
from app.database.session import SessionLocal, get_db
from app.ml.trainer import (
    DEEP_MODELS,
    is_torch_available,
    predict_on_image,
    train_model_artifact,
)
from app.models.entities import (
    AnomalyResult,
    Dataset,
    EvaluationResult,
    Inspection,
    MLModel,
    ModelVersion,
    ThermalImage,
    TrainingExperiment,
    User,
)
from app.schemas.schemas import (
    AnomalyResultOut,
    EvaluationOut,
    ExperimentOut,
    ModelVersionOut,
    PredictRequest,
    TrainRequest,
)

router = APIRouter(prefix="/ml", tags=["Machine Learning Laboratory"])


def _mv_to_out(mv: ModelVersion) -> ModelVersionOut:
    latest_eval = mv.evaluations[-1] if mv.evaluations else None
    return ModelVersionOut(
        id=mv.id,
        model_id=mv.model_id,
        model_name=mv.model.name if mv.model else None,
        model_type=mv.model.model_type if mv.model else None,
        task_type=mv.model.task_type if mv.model else None,
        version=mv.version,
        artifact_size_bytes=mv.artifact_size_bytes,
        feature_names=mv.feature_names,
        class_labels=mv.class_labels,
        hyperparameters=mv.hyperparameters or {},
        dataset_id=mv.dataset_id,
        dataset_name=f"{mv.dataset.name} v{mv.dataset.version}" if mv.dataset else None,
        is_trained=mv.is_trained,
        avg_inference_ms=mv.avg_inference_ms,
        hardware_info=mv.hardware_info,
        latest_evaluation=EvaluationOut.model_validate(latest_eval) if latest_eval else None,
        created_at=mv.created_at,
    )


def _exp_to_out(exp: TrainingExperiment) -> ExperimentOut:
    return ExperimentOut(
        id=exp.id,
        name=exp.name,
        dataset_id=exp.dataset_id,
        dataset_name=f"{exp.dataset.name} v{exp.dataset.version}" if exp.dataset else None,
        model_version_id=exp.model_version_id,
        model_type=exp.model_type,
        hyperparameters=exp.hyperparameters or {},
        status=exp.status,
        progress_pct=exp.progress_pct,
        current_epoch=exp.current_epoch,
        total_epochs=exp.total_epochs,
        history=exp.history or [],
        logs=exp.logs,
        error_message=exp.error_message,
        duration_seconds=exp.duration_seconds,
        created_at=exp.created_at,
    )


def _run_training_thread(exp_id: str, mv_id: str, dataset_dir_str: str, manifest_key: str | None, artifact_rel_key: str):
    db = SessionLocal()
    try:
        exp = db.query(TrainingExperiment).filter(TrainingExperiment.id == exp_id).first()
        mv = db.query(ModelVersion).filter(ModelVersion.id == mv_id).first()
        if not exp or not mv:
            return
        exp.status = "running"
        exp.logs = f"[{datetime.now(timezone.utc).isoformat()}] Starting {exp.model_type} training...\n"
        db.commit()

        storage = get_storage()
        ds_dir = storage.resolve_local_path(dataset_dir_str)
        artifact_path = storage.resolve_local_path(artifact_rel_key)
        history_buf = []

        def progress_cb(pct, cur_ep, tot_ep, msg, hist_entry):
            db.refresh(exp)
            exp.progress_pct = round(float(pct), 1)
            exp.current_epoch = int(cur_ep)
            exp.total_epochs = int(tot_ep)
            exp.logs = (exp.logs or "") + f"[{datetime.now(timezone.utc).strftime('%H:%M:%S')}] {msg}\n"
            if hist_entry:
                history_buf.append(hist_entry)
                exp.history = list(history_buf)
            db.commit()

        def is_cancelled_cb() -> bool:
            db.refresh(exp)
            return bool(exp.cancel_requested)

        result = train_model_artifact(
            model_type=exp.model_type,
            dataset_dir=ds_dir,
            manifest_key=manifest_key,
            artifact_path=artifact_path,
            hyperparameters=exp.hyperparameters or {},
            progress_cb=progress_cb,
            is_cancelled_cb=is_cancelled_cb,
        )

        mv.artifact_storage_key = artifact_rel_key
        mv.artifact_size_bytes = artifact_path.stat().st_size if artifact_path.is_file() else None
        mv.feature_names = result["feature_names"]
        mv.class_labels = result["class_labels"]
        mv.is_trained = True
        mv.avg_inference_ms = result["avg_inference_ms"]
        mv.hardware_info = result["hardware_info"]

        ev_data = result["evaluation"]
        ev = EvaluationResult(
            model_version_id=mv.id,
            split_name="test",
            num_samples=ev_data["num_samples"],
            has_ground_truth=ev_data["has_ground_truth"],
            accuracy=ev_data["accuracy"],
            precision=ev_data["precision"],
            recall=ev_data["recall"],
            f1_score=ev_data["f1_score"],
            roc_auc=ev_data["roc_auc"],
            confusion_matrix=ev_data["confusion_matrix"],
            roc_curve=ev_data["roc_curve"],
            pr_curve=ev_data["pr_curve"],
            class_labels=ev_data["class_labels"],
            notes=ev_data["notes"],
            inference_time_ms=ev_data["inference_time_ms"],
        )
        db.add(ev)
        exp.status = "completed"
        exp.progress_pct = 100.0
        exp.duration_seconds = result["duration_seconds"]
        exp.history = result["history"]
        exp.logs = (exp.logs or "") + f"[{datetime.now(timezone.utc).strftime('%H:%M:%S')}] Completed successfully in {result['duration_seconds']}s.\n"
        db.commit()
    except InterruptedError:
        exp = db.query(TrainingExperiment).filter(TrainingExperiment.id == exp_id).first()
        if exp:
            exp.status = "cancelled"
            exp.logs = (exp.logs or "") + "Training cancelled.\n"
            db.commit()
    except Exception as exc:
        exp = db.query(TrainingExperiment).filter(TrainingExperiment.id == exp_id).first()
        if exp:
            exp.status = "failed"
            exp.error_message = str(exc)
            exp.logs = (exp.logs or "") + f"ERROR: {exc}\n"
            db.commit()
    finally:
        db.close()


@router.get("/models", response_model=List[ModelVersionOut])
def list_models(
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = db.query(ModelVersion).order_by(ModelVersion.created_at.desc()).all()
    return [_mv_to_out(mv) for mv in rows]


@router.get("/capabilities")
def get_ml_capabilities(_user: User = Depends(get_current_user)):
    return {
        "classical_models": [
            {"id": "logistic_regression", "label": "Logistic Regression", "task": "classification"},
            {"id": "random_forest", "label": "Random Forest", "task": "classification"},
            {"id": "svm", "label": "Support Vector Machine (RBF)", "task": "classification"},
            {"id": "gradient_boosting", "label": "Gradient Boosting", "task": "classification"},
            {"id": "isolation_forest", "label": "Isolation Forest", "task": "anomaly_detection"},
        ],
        "deep_models": [
            {"id": "cnn_classifier", "label": "Thermal CNN Classifier", "task": "classification", "available": is_torch_available()},
            {"id": "conv_autoencoder", "label": "Convolutional Autoencoder", "task": "anomaly_detection", "available": is_torch_available()},
        ],
        "pytorch_available": is_torch_available(),
    }


@router.post("/train", response_model=ExperimentOut, status_code=status.HTTP_202_ACCEPTED)
def start_training(
    payload: TrainRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ds = db.query(Dataset).filter(Dataset.id == payload.dataset_id).first()
    if not ds:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    if payload.model_type in DEEP_MODELS and not is_torch_available():
        raise HTTPException(
            status_code=400,
            detail="PyTorch is not installed in this environment. Train a classical model or install torch/torchvision.",
        )

    task_type = "anomaly_detection" if payload.model_type in ("isolation_forest", "conv_autoencoder") else "classification"
    ml_model = db.query(MLModel).filter(MLModel.name == payload.model_name.strip()).first()
    if not ml_model:
        ml_model = MLModel(
            name=payload.model_name.strip(),
            model_type=payload.model_type,
            task_type=task_type,
            description=f"Trained on {ds.name} v{ds.version}",
        )
        db.add(ml_model)
        db.commit()
        db.refresh(ml_model)

    existing_count = db.query(ModelVersion).filter(ModelVersion.model_id == ml_model.id).count()
    version_str = f"1.{existing_count}.0"
    mv = ModelVersion(
        model_id=ml_model.id,
        version=version_str,
        hyperparameters=payload.hyperparameters,
        dataset_id=ds.id,
        is_trained=False,
    )
    db.add(mv)
    db.commit()
    db.refresh(mv)

    ext = "pt" if payload.model_type in DEEP_MODELS else "joblib"
    artifact_rel_key = f"models/{payload.model_type}_{uuid.uuid4().hex[:10]}.{ext}"

    exp = TrainingExperiment(
        name=payload.experiment_name.strip(),
        dataset_id=ds.id,
        model_version_id=mv.id,
        model_type=payload.model_type,
        hyperparameters=payload.hyperparameters,
        status="queued",
        total_epochs=int(payload.hyperparameters.get("epochs", 1)) if payload.model_type in DEEP_MODELS else 1,
        created_by_id=current_user.id,
    )
    db.add(exp)
    db.commit()
    db.refresh(exp)

    thread = threading.Thread(
        target=_run_training_thread,
        args=(exp.id, mv.id, ds.storage_dir, ds.manifest_key, artifact_rel_key),
        daemon=True,
    )
    thread.start()
    return _exp_to_out(exp)


@router.get("/experiments", response_model=List[ExperimentOut])
def list_experiments(
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = db.query(TrainingExperiment).order_by(TrainingExperiment.created_at.desc()).all()
    return [_exp_to_out(r) for r in rows]


@router.get("/experiments/{exp_id}", response_model=ExperimentOut)
def get_experiment(
    exp_id: str,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    exp = db.query(TrainingExperiment).filter(TrainingExperiment.id == exp_id).first()
    if not exp:
        raise HTTPException(status_code=404, detail="Experiment not found.")
    return _exp_to_out(exp)


@router.post("/experiments/{exp_id}/cancel", response_model=ExperimentOut)
def cancel_experiment(
    exp_id: str,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    exp = db.query(TrainingExperiment).filter(TrainingExperiment.id == exp_id).first()
    if not exp:
        raise HTTPException(status_code=404, detail="Experiment not found.")
    exp.cancel_requested = True
    if exp.status == "queued":
        exp.status = "cancelled"
    db.commit()
    db.refresh(exp)
    return _exp_to_out(exp)


@router.get("/evaluation/{model_version_id}", response_model=List[EvaluationOut])
def get_model_evaluations(
    model_version_id: str,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(EvaluationResult)
        .filter(EvaluationResult.model_version_id == model_version_id)
        .order_by(EvaluationResult.created_at.desc())
        .all()
    )
    return [EvaluationOut.model_validate(r) for r in rows]


@router.post("/predict/{image_id}", response_model=AnomalyResultOut)
def predict_image(
    image_id: str,
    payload: PredictRequest,
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    img = db.query(ThermalImage).filter(ThermalImage.id == image_id).first()
    if not img:
        raise HTTPException(status_code=404, detail="Thermal image not found.")
    mv = db.query(ModelVersion).filter(ModelVersion.id == payload.model_version_id).first()
    if not mv or not mv.is_trained or not mv.artifact_storage_key:
        raise HTTPException(status_code=400, detail="Selected model version is not trained or artifact is missing.")

    storage = get_storage()
    img_path = storage.resolve_local_path(img.storage_key)
    art_path = storage.resolve_local_path(mv.artifact_storage_key)
    if not art_path.is_file():
        raise HTTPException(status_code=404, detail="Model artifact file not found on disk.")

    pred = predict_on_image(art_path, mv.model.model_type, img_path, payload.threshold)
    ar = AnomalyResult(
        inspection_id=img.inspection_id,
        image_id=img.id,
        model_version_id=mv.id,
        model_name=mv.model.name,
        model_version_str=mv.version,
        method=mv.model.model_type,
        anomaly_score=pred["anomaly_score"],
        threshold=pred["threshold"],
        is_flagged=pred["is_flagged"],
        predicted_label=pred["predicted_label"],
        class_probabilities=pred["class_probabilities"],
        score_interpretation=pred["score_interpretation"],
        inference_time_ms=pred["inference_time_ms"],
    )
    insp = db.query(Inspection).filter(Inspection.id == img.inspection_id).first()
    if insp:
        insp.anomaly_status = "anomaly_flagged" if pred["is_flagged"] else "no_anomaly_flagged"
    db.add(ar)
    db.commit()
    db.refresh(ar)
    return AnomalyResultOut(
        **{
            "id": ar.id,
            "inspection_id": ar.inspection_id,
            "image_id": ar.image_id,
            "model_version_id": ar.model_version_id,
            "model_name": ar.model_name,
            "model_version_str": ar.model_version_str,
            "method": ar.method,
            "anomaly_score": ar.anomaly_score,
            "threshold": ar.threshold,
            "is_flagged": ar.is_flagged,
            "predicted_label": ar.predicted_label,
            "class_probabilities": ar.class_probabilities,
            "candidate_regions": ar.candidate_regions,
            "score_interpretation": ar.score_interpretation,
            "inference_time_ms": ar.inference_time_ms,
            "has_overlay": bool(ar.overlay_storage_key),
            "created_at": ar.created_at,
        }
    )
