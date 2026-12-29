from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List

import cv2
import numpy as np
from scipy.stats import skew, kurtosis
from skimage.feature import graycomatrix, graycoprops

from app.cv.image_io import load_image_bgr_and_gray


def extract_features_from_gray(gray: np.ndarray) -> Dict[str, Any]:
    flat = gray.astype(np.float64).ravel()
    percentiles = np.percentile(flat, [5, 25, 50, 75, 90, 95, 99])

    # 1. Statistical features
    std_val = float(np.std(flat))
    skew_val = float(skew(flat)) if std_val > 1e-8 else 0.0
    kurt_val = float(kurtosis(flat)) if std_val > 1e-8 else 0.0
    statistical = {
        "mean": round(float(np.mean(flat)), 4),
        "median": round(float(np.median(flat)), 4),
        "std": round(std_val, 4),
        "variance": round(float(np.var(flat)), 4),
        "skewness": round(skew_val, 4),
        "kurtosis": round(kurt_val, 4),
        "min": round(float(np.min(flat)), 4),
        "max": round(float(np.max(flat)), 4),
        "p5": round(float(percentiles[0]), 4),
        "p25": round(float(percentiles[1]), 4),
        "p50": round(float(percentiles[2]), 4),
        "p75": round(float(percentiles[3]), 4),
        "p90": round(float(percentiles[4]), 4),
        "p95": round(float(percentiles[5]), 4),
        "p99": round(float(percentiles[6]), 4),
        "iqr": round(float(percentiles[3] - percentiles[1]), 4),
    }

    # 2. GLCM texture features (quantized to 32 gray levels for speed & stability)
    quantized = (gray // 8).astype(np.uint8)
    glcm = graycomatrix(
        quantized,
        distances=[1, 2],
        angles=[0, np.pi / 4, np.pi / 2, 3 * np.pi / 4],
        levels=32,
        symmetric=True,
        normed=True,
    )
    texture = {
        "contrast": round(float(np.mean(graycoprops(glcm, "contrast"))), 4),
        "dissimilarity": round(float(np.mean(graycoprops(glcm, "dissimilarity"))), 4),
        "homogeneity": round(float(np.mean(graycoprops(glcm, "homogeneity"))), 4),
        "energy": round(float(np.mean(graycoprops(glcm, "energy"))), 4),
        "correlation": round(float(np.mean(graycoprops(glcm, "correlation"))), 4),
    }

    # 3. Spatial features
    grad_x = cv2.Sobel(gray, cv2.CV_64F, 1, 0, ksize=3)
    grad_y = cv2.Sobel(gray, cv2.CV_64F, 0, 1, ksize=3)
    grad_mag = np.sqrt(grad_x ** 2 + grad_y ** 2)
    edges = cv2.Canny(gray, 80, 180)
    edge_density = float(np.count_nonzero(edges)) / float(edges.size)

    p92 = float(np.percentile(gray, 92))
    _, high_mask = cv2.threshold(gray, p92, 255, cv2.THRESH_BINARY)
    high_mask = cv2.morphologyEx(high_mask, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    num_labels, _labels, stats, centroids = cv2.connectedComponentsWithStats(high_mask)
    valid_areas: List[float] = []
    valid_centroids: List[List[float]] = []
    for i in range(1, num_labels):
        area = float(stats[i, cv2.CC_STAT_AREA])
        if area >= 25:
            valid_areas.append(area)
            valid_centroids.append([float(centroids[i, 0]), float(centroids[i, 1])])

    total_area = float(gray.shape[0] * gray.shape[1])
    high_area_ratio = sum(valid_areas) / max(1.0, total_area)
    if len(valid_centroids) > 1:
        c_arr = np.array(valid_centroids)
        centroid_spread = float(
            np.mean(np.sqrt((c_arr[:, 0] - c_arr[:, 0].mean()) ** 2 + (c_arr[:, 1] - c_arr[:, 1].mean()) ** 2))
        )
    else:
        centroid_spread = 0.0

    spatial = {
        "gradient_magnitude_mean": round(float(np.mean(grad_mag)), 4),
        "gradient_magnitude_std": round(float(np.std(grad_mag)), 4),
        "gradient_magnitude_max": round(float(np.max(grad_mag)), 4),
        "edge_density": round(edge_density, 6),
        "high_intensity_region_area_px": round(float(sum(valid_areas)), 1),
        "high_intensity_area_ratio": round(high_area_ratio, 6),
        "connected_component_count": len(valid_areas),
        "region_centroid_spread_px": round(centroid_spread, 3),
    }

    flat_vector: Dict[str, float] = {}
    for k, v in statistical.items():
        flat_vector[f"stat_{k}"] = float(v)
    for k, v in texture.items():
        flat_vector[f"glcm_{k}"] = float(v)
    for k, v in spatial.items():
        flat_vector[f"spatial_{k}"] = float(v)

    histogram_bins = cv2.calcHist([gray], [0], None, [256], [0, 256]).flatten().astype(int).tolist()

    return {
        "statistical_features": statistical,
        "texture_features": texture,
        "spatial_features": spatial,
        "flat_vector": flat_vector,
        "histogram_bins": histogram_bins,
    }


def extract_features_from_path(image_path: Path) -> Dict[str, Any]:
    _bgr, gray = load_image_bgr_and_gray(image_path)
    return extract_features_from_gray(gray)
