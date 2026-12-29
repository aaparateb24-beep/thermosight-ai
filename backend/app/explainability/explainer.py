from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional

import cv2
import joblib
import numpy as np

from app.cv.image_io import encode_png, load_image_bgr_and_gray
from app.ml.features import extract_features_from_path
from app.ml.trainer import (
    CLASSICAL_MODELS,
    _load_tensor_image,
    build_autoencoder_model,
    build_cnn_model,
    is_torch_available,
)


def explain_prediction(
    artifact_path: Path,
    model_type: str,
    model_name: str,
    model_version_str: str,
    image_path: Path,
) -> Dict[str, Any]:
    """
    Generate genuine model-grounded explanations:
    - Grad-CAM for ThermalCNN
    - Reconstruction-error heatmap for ThermalAutoencoder
    - Model feature importance / coefficient contribution (or z-score deviation) for classical ML models
    """
    bgr, _gray = load_image_bgr_and_gray(image_path)
    orig_h, orig_w = bgr.shape[:2]

    if model_type == "cnn_classifier":
        if not is_torch_available():
            raise RuntimeError("PyTorch is required to generate Grad-CAM explanations for CNN models.")
        import torch

        ckpt = torch.load(artifact_path, map_location="cpu", weights_only=False)
        img_size = int(ckpt["image_size"])
        class_labels: List[str] = ckpt["class_labels"]

        model = build_cnn_model(len(class_labels))
        model.load_state_dict(ckpt["state_dict"])
        model.eval()

        # Hook the last Conv2d layer inside model.features
        target_layer = None
        for module in reversed(list(model.features.modules())):
            if isinstance(module, torch.nn.Conv2d):
                target_layer = module
                break
        if target_layer is None:
            raise RuntimeError("No convolutional layer found for Grad-CAM.")

        activations: List[torch.Tensor] = []
        gradients: List[torch.Tensor] = []

        def fwd_hook(_m, _inp, out):
            activations.append(out.detach())

        def bwd_hook(_m, _grad_in, grad_out):
            gradients.append(grad_out[0].detach())

        fh = target_layer.register_forward_hook(fwd_hook)
        bh = target_layer.register_full_backward_hook(bwd_hook)
        try:
            arr = _load_tensor_image(image_path, img_size)
            tensor = torch.from_numpy(arr.transpose(2, 0, 1)).unsqueeze(0)
            tensor.requires_grad_(True)
            logits = model(tensor)
            probs = torch.softmax(logits, dim=1)[0]
            target_idx = int(torch.argmax(probs).item())
            model.zero_grad()
            logits[0, target_idx].backward()
        finally:
            fh.remove()
            bh.remove()

        acts = activations[0][0]  # (C, H, W)
        grads = gradients[0][0]   # (C, H, W)
        weights = grads.mean(dim=(1, 2), keepdim=True)
        cam = (weights * acts).sum(dim=0).cpu().numpy()
        cam = np.maximum(cam, 0.0)
        if cam.max() > 1e-8:
            cam = cam / cam.max()
        cam_resized = cv2.resize(cam.astype(np.float32), (orig_w, orig_h), interpolation=cv2.INTER_LINEAR)
        cam_u8 = np.uint8(255 * cam_resized)
        heatmap = cv2.applyColorMap(cam_u8, cv2.COLORMAP_JET)
        overlay = cv2.addWeighted(bgr, 0.55, heatmap, 0.45, 0)

        return {
            "method": "gradcam",
            "model_used": model_name,
            "model_version_str": model_version_str,
            "target_label": class_labels[target_idx],
            "output_summary": (
                f"Grad-CAM spatial activation computed from the final Conv2d layer for predicted class "
                f"'{class_labels[target_idx]}' (softmax score={float(probs[target_idx]):.3f})."
            ),
            "heatmap_bytes": encode_png(heatmap),
            "overlay_bytes": encode_png(overlay),
            "feature_attributions": None,
            "limitations": (
                "Grad-CAM highlights coarse convolutional regions that influenced the CNN logit; "
                "it does not prove physical root cause or calibrated temperature severity."
            ),
        }

    if model_type == "conv_autoencoder":
        if not is_torch_available():
            raise RuntimeError("PyTorch is required to generate reconstruction-error maps.")
        import torch

        ckpt = torch.load(artifact_path, map_location="cpu", weights_only=False)
        img_size = int(ckpt["image_size"])
        model = build_autoencoder_model()
        model.load_state_dict(ckpt["state_dict"])
        model.eval()

        arr = _load_tensor_image(image_path, img_size)
        tensor = torch.from_numpy(arr.transpose(2, 0, 1)).unsqueeze(0)
        with torch.no_grad():
            recon = model(tensor)
            err = ((recon - tensor) ** 2).mean(dim=1)[0].numpy()

        norm = err / (err.max() + 1e-8)
        err_u8 = np.uint8(255 * cv2.resize(norm.astype(np.float32), (orig_w, orig_h)))
        heatmap = cv2.applyColorMap(err_u8, cv2.COLORMAP_INFERNO)
        overlay = cv2.addWeighted(bgr, 0.55, heatmap, 0.45, 0)

        return {
            "method": "autoencoder_error_map",
            "model_used": model_name,
            "model_version_str": model_version_str,
            "target_label": "reconstruction_error",
            "output_summary": (
                f"Per-pixel squared reconstruction error map generated (mean MSE={float(err.mean()):.5f}, "
                f"max MSE={float(err.max()):.5f})."
            ),
            "heatmap_bytes": encode_png(heatmap),
            "overlay_bytes": encode_png(overlay),
            "feature_attributions": None,
            "limitations": (
                "Reconstruction error reflects how much the pattern differs from training imagery; "
                "camera angle or lighting changes can also increase error."
            ),
        }

    if model_type in CLASSICAL_MODELS:
        bundle = joblib.load(artifact_path)
        pipeline = bundle["pipeline"]
        clf = pipeline.named_steps["clf"]
        scaler = pipeline.named_steps["scaler"]
        feature_names: List[str] = bundle["feature_names"]
        feats = extract_features_from_path(image_path)
        raw_vec = np.array([feats["flat_vector"].get(k, 0.0) for k in feature_names], dtype=np.float64)
        raw_vec = np.nan_to_num(raw_vec, nan=0.0, posinf=0.0, neginf=0.0)
        scaled_vec = scaler.transform(raw_vec.reshape(1, -1))[0]

        attributions: List[Dict[str, Any]] = []
        method = "feature_importance"
        target_label: Optional[str] = None

        if hasattr(clf, "feature_importances_"):
            importances = np.array(clf.feature_importances_, dtype=np.float64)
            # Combine global tree importance with signed standardized deviation for local context
            for i, name in enumerate(feature_names):
                attributions.append(
                    {
                        "feature": name,
                        "value": round(float(raw_vec[i]), 4),
                        "z_score": round(float(scaled_vec[i]), 3),
                        "importance": round(float(importances[i]), 5),
                        "contribution": round(float(importances[i] * scaled_vec[i]), 5),
                    }
                )
            attributions.sort(key=lambda a: abs(a["importance"]), reverse=True)
            summary = f"Global tree feature importances paired with standardized sample deviations for {model_type}."
        elif hasattr(clf, "coef_"):
            coef = np.array(clf.coef_, dtype=np.float64)
            coef_1d = coef[0] if coef.ndim == 2 else coef
            contribs = coef_1d * scaled_vec
            for i, name in enumerate(feature_names):
                attributions.append(
                    {
                        "feature": name,
                        "value": round(float(raw_vec[i]), 4),
                        "z_score": round(float(scaled_vec[i]), 3),
                        "importance": round(float(abs(contribs[i])), 5),
                        "contribution": round(float(contribs[i]), 5),
                    }
                )
            attributions.sort(key=lambda a: abs(a["contribution"]), reverse=True)
            summary = f"Linear model local log-odds contributions (coef * scaled_feature) for {model_type}."
        else:
            # Isolation Forest or RBF SVM: compute standardized deviation magnitude + occlusion sensitivity
            method = "occlusion_sensitivity"
            if model_type == "isolation_forest":
                base_score = float(-pipeline.decision_function(raw_vec.reshape(1, -1))[0])
                for i, name in enumerate(feature_names):
                    perturbed = raw_vec.copy()
                    perturbed[i] = bundle["feature_means"][i]
                    p_score = float(-pipeline.decision_function(perturbed.reshape(1, -1))[0])
                    delta = base_score - p_score  # positive = feature increased anomaly score
                    attributions.append(
                        {
                            "feature": name,
                            "value": round(float(raw_vec[i]), 4),
                            "z_score": round(float(scaled_vec[i]), 3),
                            "importance": round(abs(delta), 5),
                            "contribution": round(delta, 5),
                        }
                    )
                attributions.sort(key=lambda a: abs(a["contribution"]), reverse=True)
                target_label = "anomaly_score_delta"
                summary = "Mean-baseline occlusion sensitivity showing how each feature shifted the Isolation Forest anomaly score."
            else:
                base_prob = float(pipeline.predict_proba(raw_vec.reshape(1, -1))[0, -1])
                for i, name in enumerate(feature_names):
                    perturbed = raw_vec.copy()
                    perturbed[i] = bundle["feature_means"][i]
                    p_prob = float(pipeline.predict_proba(perturbed.reshape(1, -1))[0, -1])
                    delta = base_prob - p_prob
                    attributions.append(
                        {
                            "feature": name,
                            "value": round(float(raw_vec[i]), 4),
                            "z_score": round(float(scaled_vec[i]), 3),
                            "importance": round(abs(delta), 5),
                            "contribution": round(delta, 5),
                        }
                    )
                attributions.sort(key=lambda a: abs(a["contribution"]), reverse=True)
                target_label = "probability_delta"
                summary = "Mean-baseline occlusion sensitivity showing each feature's contribution to the SVM output."

        return {
            "method": method,
            "model_used": model_name,
            "model_version_str": model_version_str,
            "target_label": target_label,
            "output_summary": summary,
            "heatmap_bytes": None,
            "overlay_bytes": None,
            "feature_attributions": attributions[:15],
            "limitations": (
                "Feature attributions reflect statistical associations inside the trained feature space "
                "and assume feature inputs are uncorrupted. They do not imply physical causality."
            ),
        }

    raise ValueError(f"Explainability is not implemented for model type: {model_type}")
