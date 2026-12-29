from __future__ import annotations

import platform
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

import cv2
import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import (
    GradientBoostingClassifier,
    IsolationForest,
    RandomForestClassifier,
)
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_recall_curve,
    precision_score,
    recall_score,
    roc_auc_score,
    roc_curve,
)
from sklearn.model_selection import GroupShuffleSplit, StratifiedShuffleSplit, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import LabelEncoder, StandardScaler
from sklearn.svm import SVC

from app.cv.image_io import ALLOWED_EXTENSIONS, load_image_bgr_and_gray
from app.ml.features import extract_features_from_path

CLASSICAL_MODELS = {
    "logistic_regression",
    "random_forest",
    "svm",
    "gradient_boosting",
    "isolation_forest",
}
DEEP_MODELS = {"cnn_classifier", "conv_autoencoder"}


def is_torch_available() -> bool:
    try:
        import torch  # noqa: F401
        return True
    except ImportError:
        return False


def get_hardware_info() -> str:
    hw = f"CPU ({platform.processor() or platform.machine()})"
    if is_torch_available():
        import torch
        if torch.cuda.is_available():
            hw = f"CUDA ({torch.cuda.get_device_name(0)})"
        else:
            hw = f"CPU / PyTorch {torch.__version__}"
    return hw[:250]


def load_dataset_samples(
    dataset_dir: Path, manifest_key: Optional[str] = None
) -> Tuple[List[Path], List[Optional[str]], List[Optional[str]]]:
    paths: List[Path] = []
    labels: List[Optional[str]] = []
    groups: List[Optional[str]] = []

    manifest_path = (dataset_dir / manifest_key) if manifest_key else (dataset_dir / "manifest.csv")
    if manifest_path.is_file():
        df = pd.read_csv(manifest_path)
        for _, row in df.iterrows():
            fn = str(row.get("filename", "")).strip()
            p = (dataset_dir / fn).resolve()
            try:
                p.relative_to(dataset_dir.resolve())
            except ValueError:
                continue
            if not p.is_file():
                continue
            lbl = row.get("label")
            grp = None
            for col in ("equipment_id", "group_id", "session_id"):
                if col in df.columns and not pd.isna(row.get(col)):
                    grp = str(row.get(col)).strip()
                    break
            paths.append(p)
            labels.append(None if pd.isna(lbl) or str(lbl).strip() == "" else str(lbl).strip())
            groups.append(grp)
    else:
        for p in sorted(dataset_dir.rglob("*")):
            if p.is_file() and p.suffix.lower() in ALLOWED_EXTENSIONS:
                lbl = p.parent.name if p.parent != dataset_dir else None
                paths.append(p)
                labels.append(lbl)
                groups.append(None)

    return paths, labels, groups


def split_indices(
    n: int,
    labels: List[Optional[str]],
    groups: List[Optional[str]],
    test_size: float = 0.25,
    seed: int = 42,
) -> Tuple[np.ndarray, np.ndarray, str]:
    idx = np.arange(n)
    has_groups = all(g is not None for g in groups) and len(set(groups)) >= 4
    has_labels = all(l is not None for l in labels) and len(set(labels)) >= 2

    if has_groups:
        gss = GroupShuffleSplit(n_splits=1, test_size=test_size, random_state=seed)
        tr, te = next(gss.split(idx, labels if has_labels else None, groups))
        return tr, te, "group_aware"
    if has_labels:
        counts = pd.Series(labels).value_counts()
        if counts.min() >= 2:
            sss = StratifiedShuffleSplit(n_splits=1, test_size=test_size, random_state=seed)
            tr, te = next(sss.split(idx, labels))
            return tr, te, "stratified"
    tr, te = train_test_split(idx, test_size=test_size, random_state=seed)
    return tr, te, "random"


def _compute_classification_eval(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    y_prob: Optional[np.ndarray],
    class_labels: List[str],
    inference_ms: float,
) -> Dict[str, Any]:
    acc = float(accuracy_score(y_true, y_pred))
    avg = "binary" if len(class_labels) == 2 else "weighted"
    prec = float(precision_score(y_true, y_pred, average=avg, zero_division=0))
    rec = float(recall_score(y_true, y_pred, average=avg, zero_division=0))
    f1 = float(f1_score(y_true, y_pred, average=avg, zero_division=0))
    cm = confusion_matrix(y_true, y_pred, labels=list(range(len(class_labels)))).tolist()

    roc_auc: Optional[float] = None
    roc_data: Optional[Dict[str, List[float]]] = None
    pr_data: Optional[Dict[str, List[float]]] = None
    notes: List[str] = []

    if len(set(y_true.tolist())) >= 2 and y_prob is not None:
        try:
            if len(class_labels) == 2:
                pos_scores = y_prob[:, 1]
                roc_auc = float(roc_auc_score(y_true, pos_scores))
                fpr, tpr, _ = roc_curve(y_true, pos_scores)
                p_vals, r_vals, _ = precision_recall_curve(y_true, pos_scores)
                roc_data = {
                    "fpr": [round(float(x), 4) for x in fpr[:: max(1, len(fpr) // 50)]],
                    "tpr": [round(float(x), 4) for x in tpr[:: max(1, len(tpr) // 50)]],
                }
                pr_data = {
                    "precision": [round(float(x), 4) for x in p_vals[:: max(1, len(p_vals) // 50)]],
                    "recall": [round(float(x), 4) for x in r_vals[:: max(1, len(r_vals) // 50)]],
                }
            else:
                roc_auc = float(roc_auc_score(y_true, y_prob, multi_class="ovr", average="weighted"))
                notes.append("Multiclass ROC-AUC computed with weighted One-vs-Rest.")
        except Exception:
            notes.append("ROC-AUC could not be calculated for the current evaluation split.")
    else:
        notes.append("ROC-AUC requires at least two distinct ground-truth classes in the test split.")

    return {
        "has_ground_truth": True,
        "num_samples": int(len(y_true)),
        "accuracy": round(acc, 4),
        "precision": round(prec, 4),
        "recall": round(rec, 4),
        "f1_score": round(f1, 4),
        "roc_auc": round(roc_auc, 4) if roc_auc is not None else None,
        "confusion_matrix": cm,
        "roc_curve": roc_data,
        "pr_curve": pr_data,
        "class_labels": class_labels,
        "inference_time_ms": round(inference_ms, 3),
        "notes": " ".join(notes) if notes else "Evaluated on held-out split.",
    }


def _build_classical_estimator(model_type: str, params: Dict[str, Any]):
    if model_type == "logistic_regression":
        c_val = float(params.get("C", 1.0))
        return Pipeline(
            [
                ("scaler", StandardScaler()),
                ("clf", LogisticRegression(C=c_val, max_iter=1000, random_state=42)),
            ]
        )
    if model_type == "random_forest":
        n_est = int(params.get("n_estimators", 120))
        max_depth = params.get("max_depth")
        max_depth = int(max_depth) if max_depth not in (None, "", 0) else None
        return Pipeline(
            [
                ("scaler", StandardScaler()),
                (
                    "clf",
                    RandomForestClassifier(
                        n_estimators=max(10, min(500, n_est)),
                        max_depth=max_depth,
                        random_state=42,
                    ),
                ),
            ]
        )
    if model_type == "svm":
        c_val = float(params.get("C", 1.0))
        kernel = str(params.get("kernel", "rbf"))
        return Pipeline(
            [
                ("scaler", StandardScaler()),
                ("clf", SVC(C=c_val, kernel=kernel, probability=True, random_state=42)),
            ]
        )
    if model_type == "gradient_boosting":
        n_est = int(params.get("n_estimators", 100))
        lr = float(params.get("learning_rate", 0.1))
        return Pipeline(
            [
                ("scaler", StandardScaler()),
                (
                    "clf",
                    GradientBoostingClassifier(
                        n_estimators=max(10, min(500, n_est)),
                        learning_rate=max(0.01, min(1.0, lr)),
                        random_state=42,
                    ),
                ),
            ]
        )
    if model_type == "isolation_forest":
        cont = float(params.get("contamination", 0.15))
        n_est = int(params.get("n_estimators", 150))
        return Pipeline(
            [
                ("scaler", StandardScaler()),
                (
                    "clf",
                    IsolationForest(
                        n_estimators=max(20, min(500, n_est)),
                        contamination=max(0.01, min(0.45, cont)),
                        random_state=42,
                    ),
                ),
            ]
        )
    raise ValueError(f"Unsupported classical model type: {model_type}")


def train_model_artifact(
    model_type: str,
    dataset_dir: Path,
    manifest_key: Optional[str],
    artifact_path: Path,
    hyperparameters: Dict[str, Any],
    progress_cb: Optional[Callable[[float, int, int, str, Optional[Dict[str, Any]]], None]] = None,
    is_cancelled_cb: Optional[Callable[[], bool]] = None,
) -> Dict[str, Any]:
    t0 = time.perf_counter()
    paths, labels, groups = load_dataset_samples(dataset_dir, manifest_key)
    if len(paths) < 6:
        raise ValueError(
            f"Dataset has only {len(paths)} valid images. At least 6 images are required for training and held-out evaluation."
        )

    test_size = float(hyperparameters.get("test_size", 0.25))
    test_size = max(0.15, min(0.4, test_size))
    train_idx, test_idx, split_used = split_indices(len(paths), labels, groups, test_size=test_size)

    if model_type in CLASSICAL_MODELS:
        if progress_cb:
            progress_cb(15.0, 0, 1, f"Extracting image features from {len(paths)} images using {split_used} split...", None)

        feature_rows: List[Dict[str, float]] = []
        for i, p in enumerate(paths):
            if is_cancelled_cb and is_cancelled_cb():
                raise InterruptedError("Training cancelled by user.")
            feats = extract_features_from_path(p)
            feature_rows.append(feats["flat_vector"])
            if progress_cb and i % max(1, len(paths) // 6) == 0:
                pct = 15.0 + 45.0 * (i / max(1, len(paths)))
                progress_cb(pct, 0, 1, f"Extracted features {i + 1}/{len(paths)}", None)

        feature_names = sorted(feature_rows[0].keys())
        X = np.array([[row[k] for k in feature_names] for row in feature_rows], dtype=np.float64)
        X = np.nan_to_num(X, nan=0.0, posinf=0.0, neginf=0.0)
        X_train, X_test = X[train_idx], X[test_idx]

        estimator = _build_classical_estimator(model_type, hyperparameters)

        if model_type == "isolation_forest":
            # Fit only on training split
            estimator.fit(X_train)
            t_inf = time.perf_counter()
            raw_test_scores = -estimator.decision_function(X_test)  # higher = more anomalous
            inf_ms = ((time.perf_counter() - t_inf) * 1000.0) / max(1, len(X_test))

            train_scores = -estimator.decision_function(X_train)
            threshold = float(np.percentile(train_scores, 85))
            feature_means = X_train.mean(axis=0).tolist()
            feature_stds = (X_train.std(axis=0) + 1e-6).tolist()

            artifact_path.parent.mkdir(parents=True, exist_ok=True)
            joblib.dump(
                {
                    "model_type": model_type,
                    "pipeline": estimator,
                    "feature_names": feature_names,
                    "threshold": threshold,
                    "train_score_min": float(train_scores.min()),
                    "train_score_max": float(train_scores.max()),
                    "feature_means": feature_means,
                    "feature_stds": feature_stds,
                    "split_used": split_used,
                },
                artifact_path,
            )

            test_labels = [labels[i] for i in test_idx]
            has_gt = all(l is not None for l in test_labels) and len(set(test_labels)) >= 2
            eval_dict: Dict[str, Any] = {
                "has_ground_truth": False,
                "num_samples": int(len(X_test)),
                "accuracy": None,
                "precision": None,
                "recall": None,
                "f1_score": None,
                "roc_auc": None,
                "confusion_matrix": None,
                "roc_curve": None,
                "pr_curve": None,
                "class_labels": None,
                "inference_time_ms": round(inf_ms, 3),
                "notes": (
                    f"Unsupervised anomaly scoring (split={split_used}, threshold={threshold:.4f}). "
                    f"Mean test anomaly score: {float(np.mean(raw_test_scores)):.4f}."
                ),
            }
            if has_gt:
                unique_lbls = sorted(set(test_labels))
                # Treat rarer or non-nominal label as positive anomaly class
                anomaly_lbl = next(
                    (l for l in unique_lbls if any(w in l.lower() for w in ("anom", "elev", "fault", "hot", "defect"))),
                    unique_lbls[-1],
                )
                y_true = np.array([1 if l == anomaly_lbl else 0 for l in test_labels])
                y_pred = (raw_test_scores >= threshold).astype(int)
                roc_auc = None
                try:
                    roc_auc = round(float(roc_auc_score(y_true, raw_test_scores)), 4)
                except Exception:
                    pass
                eval_dict.update(
                    {
                        "has_ground_truth": True,
                        "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
                        "precision": round(float(precision_score(y_true, y_pred, zero_division=0)), 4),
                        "recall": round(float(recall_score(y_true, y_pred, zero_division=0)), 4),
                        "f1_score": round(float(f1_score(y_true, y_pred, zero_division=0)), 4),
                        "roc_auc": roc_auc,
                        "confusion_matrix": confusion_matrix(y_true, y_pred, labels=[0, 1]).tolist(),
                        "class_labels": ["normal_ref", anomaly_lbl],
                        "notes": f"Anomaly detection evaluated against labels (positive={anomaly_lbl}, split={split_used}).",
                    }
                )
            if progress_cb:
                progress_cb(
                    100.0, 1, 1, f"Isolation Forest trained & evaluated in {time.perf_counter()-t0:.2f}s.",
                    {"epoch": 1, "train_score_mean": round(float(train_scores.mean()), 4), "test_score_mean": round(float(raw_test_scores.mean()), 4)},
                )
            return {
                "feature_names": feature_names,
                "class_labels": eval_dict.get("class_labels") or ["normal_ref", "anomaly_flagged"],
                "evaluation": eval_dict,
                "history": [{"epoch": 1, "threshold": round(threshold, 4)}],
                "duration_seconds": round(time.perf_counter() - t0, 2),
                "hardware_info": get_hardware_info(),
                "avg_inference_ms": round(inf_ms, 3),
                "split_used": split_used,
            }

        # Supervised classical classifier
        if not all(l is not None for l in labels):
            raise ValueError("Supervised classification requires labels for all images in the dataset manifest.")
        le = LabelEncoder()
        y_all = le.fit_transform(labels)
        class_labels = [str(c) for c in le.classes_]
        if len(class_labels) < 2:
            raise ValueError("Supervised classification requires at least 2 distinct classes.")

        y_train, y_test = y_all[train_idx], y_all[test_idx]
        if len(set(y_train.tolist())) < 2:
            raise ValueError("Training split ended up with fewer than 2 classes; adjust split or add more samples.")

        estimator.fit(X_train, y_train)
        t_inf = time.perf_counter()
        y_pred = estimator.predict(X_test)
        y_prob = estimator.predict_proba(X_test) if hasattr(estimator, "predict_proba") else None
        inf_ms = ((time.perf_counter() - t_inf) * 1000.0) / max(1, len(X_test))

        # Background stats for permutation / z-score attribution
        feature_means = X_train.mean(axis=0).tolist()
        feature_stds = (X_train.std(axis=0) + 1e-6).tolist()

        artifact_path.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump(
            {
                "model_type": model_type,
                "pipeline": estimator,
                "label_encoder": le,
                "class_labels": class_labels,
                "feature_names": feature_names,
                "feature_means": feature_means,
                "feature_stds": feature_stds,
                "split_used": split_used,
                "X_test_sample": X_test[: min(20, len(X_test))].tolist(),
                "y_test_sample": y_test[: min(20, len(y_test))].tolist(),
            },
            artifact_path,
        )

        eval_dict = _compute_classification_eval(y_test, y_pred, y_prob, class_labels, inf_ms)
        eval_dict["notes"] = f"Split strategy: {split_used}. {eval_dict['notes']}"
        if progress_cb:
            progress_cb(
                100.0, 1, 1, f"{model_type} trained (test F1={eval_dict['f1_score']}, acc={eval_dict['accuracy']}).",
                {"epoch": 1, "val_accuracy": eval_dict["accuracy"], "val_f1": eval_dict["f1_score"]},
            )
        return {
            "feature_names": feature_names,
            "class_labels": class_labels,
            "evaluation": eval_dict,
            "history": [{"epoch": 1, "val_accuracy": eval_dict["accuracy"], "val_f1": eval_dict["f1_score"]}],
            "duration_seconds": round(time.perf_counter() - t0, 2),
            "hardware_info": get_hardware_info(),
            "avg_inference_ms": round(inf_ms, 3),
            "split_used": split_used,
        }

    # Deep Learning Models (PyTorch)
    if model_type in DEEP_MODELS:
        if not is_torch_available():
            raise RuntimeError(
                "PyTorch is not installed in the current backend environment. "
                "Install torch and torchvision (CPU build) or use Docker to train CNN / Autoencoder models."
            )
        return _train_pytorch_model(
            model_type=model_type,
            paths=paths,
            labels=labels,
            train_idx=train_idx,
            test_idx=test_idx,
            split_used=split_used,
            artifact_path=artifact_path,
            hyperparameters=hyperparameters,
            progress_cb=progress_cb,
            is_cancelled_cb=is_cancelled_cb,
            t0=t0,
        )

    raise ValueError(f"Unsupported model type: '{model_type}'.")


def _load_tensor_image(path: Path, size: int = 96) -> np.ndarray:
    bgr, _ = load_image_bgr_and_gray(path)
    rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
    resized = cv2.resize(rgb, (size, size), interpolation=cv2.INTER_AREA)
    return resized.astype(np.float32) / 255.0


def build_cnn_model(num_classes: int):
    import torch.nn as nn

    class ThermalCNN(nn.Module):
        def __init__(self, n_classes: int):
            super().__init__()
            self.features = nn.Sequential(
                nn.Conv2d(3, 16, kernel_size=3, padding=1),
                nn.BatchNorm2d(16),
                nn.ReLU(inplace=True),
                nn.MaxPool2d(2),
                nn.Conv2d(16, 32, kernel_size=3, padding=1),
                nn.BatchNorm2d(32),
                nn.ReLU(inplace=True),
                nn.MaxPool2d(2),
                nn.Conv2d(32, 64, kernel_size=3, padding=1),
                nn.BatchNorm2d(64),
                nn.ReLU(inplace=True),
            )
            self.pool = nn.AdaptiveAvgPool2d((1, 1))
            self.classifier = nn.Sequential(
                nn.Flatten(),
                nn.Dropout(0.25),
                nn.Linear(64, n_classes),
            )

        def forward(self, x):
            x = self.features(x)
            x = self.pool(x)
            return self.classifier(x)

    return ThermalCNN(num_classes)


def build_autoencoder_model():
    import torch.nn as nn

    class ThermalAutoencoder(nn.Module):
        def __init__(self):
            super().__init__()
            self.encoder = nn.Sequential(
                nn.Conv2d(3, 16, 3, stride=2, padding=1),
                nn.ReLU(inplace=True),
                nn.Conv2d(16, 32, 3, stride=2, padding=1),
                nn.ReLU(inplace=True),
            )
            self.decoder = nn.Sequential(
                nn.ConvTranspose2d(32, 16, 3, stride=2, padding=1, output_padding=1),
                nn.ReLU(inplace=True),
                nn.ConvTranspose2d(16, 3, 3, stride=2, padding=1, output_padding=1),
                nn.Sigmoid(),
            )

        def forward(self, x):
            return self.decoder(self.encoder(x))

    return ThermalAutoencoder()


def _train_pytorch_model(
    model_type: str,
    paths: List[Path],
    labels: List[Optional[str]],
    train_idx: np.ndarray,
    test_idx: np.ndarray,
    split_used: str,
    artifact_path: Path,
    hyperparameters: Dict[str, Any],
    progress_cb,
    is_cancelled_cb,
    t0: float,
) -> Dict[str, Any]:
    import torch
    import torch.nn as nn
    from torch.utils.data import DataLoader, TensorDataset

    torch.manual_seed(42)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    img_size = int(hyperparameters.get("image_size", 96))
    epochs = max(1, min(30, int(hyperparameters.get("epochs", 8))))
    batch_size = max(2, min(64, int(hyperparameters.get("batch_size", 8))))
    lr = float(hyperparameters.get("learning_rate", 1e-3))

    imgs = np.stack([_load_tensor_image(p, img_size) for p in paths], axis=0)
    imgs_t = torch.from_numpy(imgs.transpose(0, 3, 1, 2))
    history: List[Dict[str, Any]] = []

    if model_type == "cnn_classifier":
        if not all(l is not None for l in labels):
            raise ValueError("CNN classifier requires class labels for all dataset images.")
        le = LabelEncoder()
        y_all = torch.from_numpy(le.fit_transform(labels)).long()
        class_labels = [str(c) for c in le.classes_]
        if len(class_labels) < 2:
            raise ValueError("CNN classifier requires at least 2 classes.")

        train_ds = TensorDataset(imgs_t[train_idx], y_all[train_idx])
        test_x, test_y = imgs_t[test_idx], y_all[test_idx]
        loader = DataLoader(train_ds, batch_size=batch_size, shuffle=True)

        model = build_cnn_model(len(class_labels)).to(device)
        opt = torch.optim.Adam(model.parameters(), lr=lr)
        crit = nn.CrossEntropyLoss()

        for ep in range(1, epochs + 1):
            if is_cancelled_cb and is_cancelled_cb():
                raise InterruptedError("Training cancelled by user.")
            model.train()
            tr_loss = 0.0
            for bx, by in loader:
                bx, by = bx.to(device), by.to(device)
                opt.zero_grad()
                out = model(bx)
                loss = crit(out, by)
                loss.backward()
                opt.step()
                tr_loss += float(loss.item()) * len(bx)
            tr_loss /= max(1, len(train_ds))

            model.eval()
            with torch.no_grad():
                val_out = model(test_x.to(device))
                val_loss = float(crit(val_out, test_y.to(device)).item())
                val_pred = val_out.argmax(dim=1).cpu().numpy()
                val_acc = float(accuracy_score(test_y.numpy(), val_pred))

            entry = {
                "epoch": ep,
                "train_loss": round(tr_loss, 4),
                "val_loss": round(val_loss, 4),
                "val_accuracy": round(val_acc, 4),
            }
            history.append(entry)
            if progress_cb:
                progress_cb(
                    (ep / epochs) * 100.0,
                    ep,
                    epochs,
                    f"Epoch {ep}/{epochs} — train_loss={tr_loss:.4f}, val_loss={val_loss:.4f}, val_acc={val_acc:.3f}",
                    entry,
                )

        model.eval()
        t_inf = time.perf_counter()
        with torch.no_grad():
            logits = model(test_x.to(device))
            probs = torch.softmax(logits, dim=1).cpu().numpy()
            preds = probs.argmax(axis=1)
        inf_ms = ((time.perf_counter() - t_inf) * 1000.0) / max(1, len(test_x))

        artifact_path.parent.mkdir(parents=True, exist_ok=True)
        torch.save(
            {
                "model_type": "cnn_classifier",
                "state_dict": model.state_dict(),
                "class_labels": class_labels,
                "image_size": img_size,
                "split_used": split_used,
            },
            artifact_path,
        )
        eval_dict = _compute_classification_eval(test_y.numpy(), preds, probs, class_labels, inf_ms)
        eval_dict["notes"] = f"Split strategy: {split_used}. PyTorch CPU/GPU CNN. {eval_dict['notes']}"
        return {
            "feature_names": [f"rgb_pixel_{img_size}x{img_size}"],
            "class_labels": class_labels,
            "evaluation": eval_dict,
            "history": history,
            "duration_seconds": round(time.perf_counter() - t0, 2),
            "hardware_info": get_hardware_info(),
            "avg_inference_ms": round(inf_ms, 3),
            "split_used": split_used,
        }

    # Convolutional Autoencoder
    train_x = imgs_t[train_idx]
    test_x = imgs_t[test_idx]
    loader = DataLoader(TensorDataset(train_x), batch_size=batch_size, shuffle=True)
    model = build_autoencoder_model().to(device)
    opt = torch.optim.Adam(model.parameters(), lr=lr)
    crit = nn.MSELoss()

    for ep in range(1, epochs + 1):
        if is_cancelled_cb and is_cancelled_cb():
            raise InterruptedError("Training cancelled by user.")
        model.train()
        tr_loss = 0.0
        for (bx,) in loader:
            bx = bx.to(device)
            opt.zero_grad()
            recon = model(bx)
            loss = crit(recon, bx)
            loss.backward()
            opt.step()
            tr_loss += float(loss.item()) * len(bx)
        tr_loss /= max(1, len(train_x))

        model.eval()
        with torch.no_grad():
            v_recon = model(test_x.to(device))
            val_loss = float(crit(v_recon, test_x.to(device)).item())
        entry = {"epoch": ep, "train_loss": round(tr_loss, 5), "val_loss": round(val_loss, 5)}
        history.append(entry)
        if progress_cb:
            progress_cb(
                (ep / epochs) * 100.0,
                ep,
                epochs,
                f"Epoch {ep}/{epochs} — recon_train_mse={tr_loss:.5f}, val_mse={val_loss:.5f}",
                entry,
            )

    model.eval()
    with torch.no_grad():
        tr_err = ((model(train_x.to(device)) - train_x.to(device)) ** 2).mean(dim=(1, 2, 3)).cpu().numpy()
        t_inf = time.perf_counter()
        te_err = ((model(test_x.to(device)) - test_x.to(device)) ** 2).mean(dim=(1, 2, 3)).cpu().numpy()
        inf_ms = ((time.perf_counter() - t_inf) * 1000.0) / max(1, len(test_x))

    threshold = float(np.percentile(tr_err, 90))
    artifact_path.parent.mkdir(parents=True, exist_ok=True)
    torch.save(
        {
            "model_type": "conv_autoencoder",
            "state_dict": model.state_dict(),
            "image_size": img_size,
            "threshold": threshold,
            "split_used": split_used,
        },
        artifact_path,
    )
    eval_dict = {
        "has_ground_truth": False,
        "num_samples": int(len(test_x)),
        "accuracy": None,
        "precision": None,
        "recall": None,
        "f1_score": None,
        "roc_auc": None,
        "confusion_matrix": None,
        "roc_curve": None,
        "pr_curve": None,
        "class_labels": None,
        "inference_time_ms": round(inf_ms, 3),
        "notes": (
            f"Autoencoder reconstruction MSE on held-out split ({split_used}): "
            f"mean={float(te_err.mean()):.5f}, 90th-pct threshold={threshold:.5f}. "
            "No ground-truth accuracy reported for unsupervised reconstruction."
        ),
    }
    return {
        "feature_names": [f"rgb_recon_{img_size}x{img_size}"],
        "class_labels": ["normal_ref", "high_reconstruction_error"],
        "evaluation": eval_dict,
        "history": history,
        "duration_seconds": round(time.perf_counter() - t0, 2),
        "hardware_info": get_hardware_info(),
        "avg_inference_ms": round(inf_ms, 3),
        "split_used": split_used,
    }


def predict_on_image(
    artifact_path: Path,
    model_type: str,
    image_path: Path,
    override_threshold: Optional[float] = None,
) -> Dict[str, Any]:
    """Run real inference on a single thermal image using a saved model artifact."""
    t0 = time.perf_counter()

    if model_type in CLASSICAL_MODELS:
        bundle = joblib.load(artifact_path)
        pipeline = bundle["pipeline"]
        feature_names: List[str] = bundle["feature_names"]
        feats = extract_features_from_path(image_path)
        vec = np.array([[feats["flat_vector"].get(k, 0.0) for k in feature_names]], dtype=np.float64)
        vec = np.nan_to_num(vec, nan=0.0, posinf=0.0, neginf=0.0)

        if model_type == "isolation_forest":
            raw_score = float(-pipeline.decision_function(vec)[0])
            threshold = float(override_threshold) if override_threshold is not None else float(bundle["threshold"])
            is_flagged = raw_score >= threshold
            inf_ms = (time.perf_counter() - t0) * 1000.0
            return {
                "anomaly_score": round(raw_score, 5),
                "threshold": round(threshold, 5),
                "is_flagged": bool(is_flagged),
                "predicted_label": "anomaly_flagged" if is_flagged else "no_anomaly_flagged",
                "class_probabilities": None,
                "inference_time_ms": round(inf_ms, 2),
                "features_used": dict(zip(feature_names, [round(float(x), 4) for x in vec[0]])),
                "score_interpretation": (
                    "Isolation Forest decision-function anomaly score (higher = less similar to training distribution). "
                    "This is NOT a fault probability and does NOT confirm equipment failure."
                ),
            }

        probs_arr = pipeline.predict_proba(vec)[0] if hasattr(pipeline, "predict_proba") else None
        pred_idx = int(pipeline.predict(vec)[0])
        class_labels: List[str] = bundle["class_labels"]
        pred_label = class_labels[pred_idx]
        class_probs = (
            {class_labels[i]: round(float(probs_arr[i]), 4) for i in range(len(class_labels))}
            if probs_arr is not None
            else None
        )
        # Anomaly score derived from non-nominal class probability if binary, else 1 - max prob for nominal
        anomaly_idx = next(
            (i for i, c in enumerate(class_labels) if any(w in c.lower() for w in ("anom", "elev", "fault", "hot", "defect"))),
            len(class_labels) - 1,
        )
        score = float(probs_arr[anomaly_idx]) if probs_arr is not None else (1.0 if pred_idx == anomaly_idx else 0.0)
        threshold = float(override_threshold) if override_threshold is not None else 0.5
        is_flagged = score >= threshold
        inf_ms = (time.perf_counter() - t0) * 1000.0
        return {
            "anomaly_score": round(score, 5),
            "threshold": round(threshold, 5),
            "is_flagged": bool(is_flagged),
            "predicted_label": pred_label,
            "class_probabilities": class_probs,
            "inference_time_ms": round(inf_ms, 2),
            "features_used": dict(zip(feature_names, [round(float(x), 4) for x in vec[0]])),
            "score_interpretation": (
                f"Classifier output score for '{class_labels[anomaly_idx]}' (not a calibrated industrial fault probability). "
                "Requires human engineering review."
            ),
        }

    # PyTorch models
    if not is_torch_available():
        raise RuntimeError("PyTorch is required to run inference with this deep learning model.")
    import torch

    ckpt = torch.load(artifact_path, map_location="cpu", weights_only=False)
    img_size = int(ckpt["image_size"])
    arr = _load_tensor_image(image_path, img_size)
    tensor = torch.from_numpy(arr.transpose(2, 0, 1)).unsqueeze(0)

    if model_type == "cnn_classifier":
        class_labels = ckpt["class_labels"]
        model = build_cnn_model(len(class_labels))
        model.load_state_dict(ckpt["state_dict"])
        model.eval()
        with torch.no_grad():
            logits = model(tensor)
            probs = torch.softmax(logits, dim=1)[0].numpy()
        pred_idx = int(probs.argmax())
        anomaly_idx = next(
            (i for i, c in enumerate(class_labels) if any(w in c.lower() for w in ("anom", "elev", "fault", "hot", "defect"))),
            len(class_labels) - 1,
        )
        score = float(probs[anomaly_idx])
        threshold = float(override_threshold) if override_threshold is not None else 0.5
        inf_ms = (time.perf_counter() - t0) * 1000.0
        return {
            "anomaly_score": round(score, 5),
            "threshold": round(threshold, 5),
            "is_flagged": bool(score >= threshold),
            "predicted_label": class_labels[pred_idx],
            "class_probabilities": {class_labels[i]: round(float(probs[i]), 4) for i in range(len(class_labels))},
            "inference_time_ms": round(inf_ms, 2),
            "score_interpretation": (
                "CNN softmax output relative to its training dataset classes. "
                "Not a certified fault probability; use Grad-CAM to inspect spatial attribution."
            ),
        }

    # Autoencoder
    model = build_autoencoder_model()
    model.load_state_dict(ckpt["state_dict"])
    model.eval()
    with torch.no_grad():
        recon = model(tensor)
        err_map = ((recon - tensor) ** 2).mean(dim=1)[0].numpy()
        mse = float(err_map.mean())
    threshold = float(override_threshold) if override_threshold is not None else float(ckpt["threshold"])
    inf_ms = (time.perf_counter() - t0) * 1000.0
    return {
        "anomaly_score": round(mse, 6),
        "threshold": round(threshold, 6),
        "is_flagged": bool(mse >= threshold),
        "predicted_label": "high_reconstruction_error" if mse >= threshold else "within_reconstruction_baseline",
        "class_probabilities": None,
        "inference_time_ms": round(inf_ms, 2),
        "score_interpretation": (
            "Convolutional autoencoder reconstruction MSE (higher = pattern diverges from training set). "
            "NOT a fault probability."
        ),
    }
