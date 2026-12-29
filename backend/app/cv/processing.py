from __future__ import annotations

import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import cv2
import numpy as np

from app.cv.image_io import load_image_bgr_and_gray, encode_png


def _ensure_odd(val: int, min_val: int = 1, max_val: int = 51) -> int:
    v = max(min_val, min(max_val, int(val)))
    if v % 2 == 0:
        v += 1
    return v


def compute_histogram_stats(gray: np.ndarray) -> Dict[str, Any]:
    hist = cv2.calcHist([gray], [0], None, [256], [0, 256]).flatten().astype(int).tolist()
    flat = gray.astype(np.float64).ravel()
    percentiles = np.percentile(flat, [5, 25, 50, 75, 90, 95, 99])
    return {
        "bins": hist,
        "mean": round(float(np.mean(flat)), 4),
        "median": round(float(np.median(flat)), 4),
        "std": round(float(np.std(flat)), 4),
        "min": round(float(np.min(flat)), 4),
        "max": round(float(np.max(flat)), 4),
        "percentiles": {
            "p5": round(float(percentiles[0]), 4),
            "p25": round(float(percentiles[1]), 4),
            "p50": round(float(percentiles[2]), 4),
            "p75": round(float(percentiles[3]), 4),
            "p90": round(float(percentiles[4]), 4),
            "p95": round(float(percentiles[5]), 4),
            "p99": round(float(percentiles[6]), 4),
        },
        "disclaimer": (
            "Image intensity statistics (0-255 pixel scale) are NOT automatically "
            "equivalent to physical temperature measurements unless calibrated radiometric data is present."
        ),
    }


def apply_operation(
    image_path: Path,
    operation: str,
    parameters: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    params = parameters or {}
    t0 = time.perf_counter()
    bgr, gray = load_image_bgr_and_gray(image_path)
    processed: np.ndarray
    overlay_bytes: Optional[bytes] = None
    summary: Dict[str, Any] = {"operation": operation, "parameters": params}

    if operation == "gaussian_blur":
        k = _ensure_odd(params.get("kernel_size", 5), 3, 51)
        sigma = float(params.get("sigma", 1.2))
        sigma = max(0.0, min(20.0, sigma))
        processed = cv2.GaussianBlur(bgr, (k, k), sigmaX=sigma)
        summary["parameters"] = {"kernel_size": k, "sigma": sigma}

    elif operation == "median_blur":
        k = _ensure_odd(params.get("kernel_size", 5), 3, 31)
        processed = cv2.medianBlur(bgr, k)
        summary["parameters"] = {"kernel_size": k}

    elif operation == "bilateral_filter":
        d = max(1, min(15, int(params.get("d", 7))))
        sigma_color = float(params.get("sigma_color", 50))
        sigma_space = float(params.get("sigma_space", 50))
        processed = cv2.bilateralFilter(bgr, d, sigma_color, sigma_space)
        summary["parameters"] = {
            "d": d,
            "sigma_color": sigma_color,
            "sigma_space": sigma_space,
        }

    elif operation == "clahe":
        clip_limit = max(0.5, min(20.0, float(params.get("clip_limit", 2.0))))
        tile_grid = max(2, min(32, int(params.get("tile_grid_size", 8))))
        clahe = cv2.createCLAHE(clipLimit=clip_limit, tileGridSize=(tile_grid, tile_grid))
        enhanced = clahe.apply(gray)
        processed = cv2.cvtColor(enhanced, cv2.COLOR_GRAY2BGR)
        summary["parameters"] = {"clip_limit": clip_limit, "tile_grid_size": tile_grid}

    elif operation == "hist_eq":
        eq = cv2.equalizeHist(gray)
        processed = cv2.cvtColor(eq, cv2.COLOR_GRAY2BGR)

    elif operation == "contrast_brightness":
        alpha = max(0.1, min(4.0, float(params.get("alpha", 1.2))))
        beta = max(-150.0, min(150.0, float(params.get("beta", 0.0))))
        processed = cv2.convertScaleAbs(bgr, alpha=alpha, beta=beta)
        summary["parameters"] = {"alpha": alpha, "beta": beta}

    elif operation == "normalize":
        min_v = max(0, min(254, int(params.get("min_val", 0))))
        max_v = max(min_v + 1, min(255, int(params.get("max_val", 255))))
        norm = cv2.normalize(gray, None, min_v, max_v, cv2.NORM_MINMAX)
        processed = cv2.cvtColor(norm, cv2.COLOR_GRAY2BGR)
        summary["parameters"] = {"min_val": min_v, "max_val": max_v}

    elif operation == "grayscale":
        processed = cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR)

    elif operation == "resize":
        target_w = max(32, min(2048, int(params.get("width", min(bgr.shape[1], 640)))))
        target_h = max(32, min(2048, int(params.get("height", min(bgr.shape[0], 480)))))
        processed = cv2.resize(bgr, (target_w, target_h), interpolation=cv2.INTER_AREA)
        summary["parameters"] = {"width": target_w, "height": target_h}

    elif operation == "pipeline":
        k = _ensure_odd(params.get("kernel_size", 5), 3, 15)
        clip = max(0.5, min(10.0, float(params.get("clip_limit", 2.0))))
        tile = max(2, min(16, int(params.get("tile_grid_size", 8))))
        denoised = cv2.GaussianBlur(gray, (k, k), 0)
        clahe = cv2.createCLAHE(clipLimit=clip, tileGridSize=(tile, tile))
        enhanced = clahe.apply(denoised)
        norm = cv2.normalize(enhanced, None, 0, 255, cv2.NORM_MINMAX)
        processed = cv2.cvtColor(norm, cv2.COLOR_GRAY2BGR)
        summary["parameters"] = {
            "steps": ["grayscale", "gaussian_blur", "clahe", "normalize"],
            "kernel_size": k,
            "clip_limit": clip,
            "tile_grid_size": tile,
        }

    elif operation == "roi":
        h, w = gray.shape
        x = max(0, min(w - 2, int(params.get("x", w // 4))))
        y = max(0, min(h - 2, int(params.get("y", h // 4))))
        rw = max(2, min(w - x, int(params.get("width", w // 2))))
        rh = max(2, min(h - y, int(params.get("height", h // 2))))
        crop_gray = gray[y : y + rh, x : x + rw]
        crop_bgr = bgr[y : y + rh, x : x + rw]
        processed = crop_bgr
        overlay = bgr.copy()
        cv2.rectangle(overlay, (x, y), (x + rw, y + rh), (255, 212, 0), 2)
        overlay_bytes = encode_png(overlay)
        roi_flat = crop_gray.astype(np.float64)
        summary["roi"] = {
            "x": x,
            "y": y,
            "width": rw,
            "height": rh,
            "pixel_count": int(roi_flat.size),
            "mean_intensity": round(float(np.mean(roi_flat)), 4),
            "min_intensity": round(float(np.min(roi_flat)), 4),
            "max_intensity": round(float(np.max(roi_flat)), 4),
            "std_intensity": round(float(np.std(roi_flat)), 4),
            "note": (
                "Intensity statistics are pixel-based (0-255), not calibrated physical temperatures."
            ),
        }

    elif operation == "hotspot_candidates":
        method = str(params.get("method", "percentile")).lower()
        percentile = max(50.0, min(99.9, float(params.get("percentile", 92.0))))
        min_area = max(10, int(params.get("min_area", 80)))
        smooth_k = _ensure_odd(params.get("smooth_kernel", 5), 1, 15)

        work = cv2.GaussianBlur(gray, (smooth_k, smooth_k), 0) if smooth_k >= 3 else gray
        if method == "adaptive":
            block_size = _ensure_odd(params.get("block_size", 31), 5, 101)
            c_val = float(params.get("c_value", -12))
            mask = cv2.adaptiveThreshold(
                work, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, block_size, c_val
            )
            thresh_used = f"adaptive(block={block_size}, c={c_val})"
            thresh_value = None
        else:
            thresh_value = float(np.percentile(work, percentile))
            _, mask = cv2.threshold(work, thresh_value, 255, cv2.THRESH_BINARY)
            thresh_used = f"percentile({percentile}th -> {round(thresh_value, 2)})"

        # Morphological cleanup
        kernel = np.ones((3, 3), np.uint8)
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel, iterations=1)
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel, iterations=1)

        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        overlay = bgr.copy()
        heat_tint = cv2.applyColorMap(gray, cv2.COLORMAP_INFERNO)
        img_area = float(gray.shape[0] * gray.shape[1])
        img_mean = float(np.mean(gray))
        img_std = float(np.std(gray)) + 1e-6

        regions: List[Dict[str, Any]] = []
        for idx, cnt in enumerate(contours):
            area = float(cv2.contourArea(cnt))
            if area < min_area:
                continue
            x, y, rw, rh = cv2.boundingRect(cnt)
            region_mask = np.zeros_like(gray)
            cv2.drawContours(region_mask, [cnt], -1, 255, -1)
            vals = gray[region_mask == 255].astype(np.float64)
            if vals.size == 0:
                continue
            m = cv2.moments(cnt)
            cx = float(m["m10"] / m["m00"]) if m["m00"] else x + rw / 2.0
            cy = float(m["m01"] / m["m00"]) if m["m00"] else y + rh / 2.0
            mean_val = float(np.mean(vals))
            max_val = float(np.max(vals))
            regions.append(
                {
                    "region_id": len(regions) + 1,
                    "label": "High-intensity candidate region",
                    "area_px": round(area, 1),
                    "area_pct": round((area / img_area) * 100.0, 3),
                    "bbox": {"x": int(x), "y": int(y), "width": int(rw), "height": int(rh)},
                    "centroid": {"x": round(cx, 1), "y": round(cy, 1)},
                    "mean_intensity": round(mean_val, 3),
                    "max_intensity": round(max_val, 3),
                    "relative_z_score": round((mean_val - img_mean) / img_std, 3),
                }
            )
            cv2.drawContours(overlay, [cnt], -1, (0, 235, 255), 2)
            cv2.rectangle(overlay, (x, y), (x + rw, y + rh), (0, 140, 255), 1)
            cv2.putText(
                overlay,
                f"R{len(regions)}",
                (x, max(14, y - 4)),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.5,
                (0, 235, 255),
                1,
                cv2.LINE_AA,
            )

        regions.sort(key=lambda r: r["mean_intensity"], reverse=True)
        for i, r in enumerate(regions):
            r["region_id"] = i + 1

        processed = mask
        processed = cv2.cvtColor(processed, cv2.COLOR_GRAY2BGR)
        blended = cv2.addWeighted(overlay, 0.78, heat_tint, 0.22, 0)
        overlay_bytes = encode_png(blended)
        summary.update(
            {
                "method": method,
                "threshold_description": thresh_used,
                "threshold_value": round(thresh_value, 3) if thresh_value is not None else None,
                "min_area": min_area,
                "candidate_count": len(regions),
                "candidate_regions": regions,
                "disclaimer": (
                    "Detected regions are 'high-intensity candidate regions' based on relative "
                    "pixel intensity. They are NOT confirmed physical hotspots or equipment failures."
                ),
            }
        )
    else:
        raise ValueError(f"Unsupported image processing operation: '{operation}'.")

    proc_gray = (
        processed if processed.ndim == 2 else cv2.cvtColor(processed, cv2.COLOR_BGR2GRAY)
    )
    summary["original_histogram"] = compute_histogram_stats(gray)
    summary["processed_histogram"] = compute_histogram_stats(proc_gray)
    summary["output_dimensions"] = {
        "width": int(processed.shape[1]),
        "height": int(processed.shape[0]),
    }

    duration_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    return {
        "processed_bytes": encode_png(processed),
        "overlay_bytes": overlay_bytes,
        "result_summary": summary,
        "duration_ms": duration_ms,
    }
