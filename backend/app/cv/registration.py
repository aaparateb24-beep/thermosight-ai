from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional

import cv2
import numpy as np
from skimage.metrics import structural_similarity as ssim

from app.cv.image_io import load_image_bgr_and_gray, encode_png


def compare_inspection_images(
    prev_path: Path,
    curr_path: Path,
    prev_meta: Dict[str, Any],
    curr_meta: Dict[str, Any],
) -> Dict[str, Any]:
    prev_bgr, prev_gray = load_image_bgr_and_gray(prev_path)
    curr_bgr, curr_gray = load_image_bgr_and_gray(curr_path)

    warnings: List[str] = []

    ph, pw = prev_gray.shape
    ch, cw = curr_gray.shape

    if (pw, ph) != (cw, ch):
        warnings.append(
            f"Image resolutions differ ({pw}x{ph} vs {cw}x{ch}). Current image was resized for comparison."
        )
        curr_resized_bgr = cv2.resize(curr_bgr, (pw, ph), interpolation=cv2.INTER_AREA)
        curr_resized_gray = cv2.resize(curr_gray, (pw, ph), interpolation=cv2.INTER_AREA)
    else:
        curr_resized_bgr = curr_bgr
        curr_resized_gray = curr_gray

    prev_aspect = pw / max(1, ph)
    curr_aspect = cw / max(1, ch)
    if abs(prev_aspect - curr_aspect) > 0.15:
        warnings.append(
            f"Aspect ratios differ substantially ({prev_aspect:.2f} vs {curr_aspect:.2f}); "
            "geometry may not be directly comparable."
        )

    if prev_meta.get("camera_device") and curr_meta.get("camera_device"):
        if prev_meta["camera_device"].strip().lower() != curr_meta["camera_device"].strip().lower():
            warnings.append(
                "Camera/device differs between inspections; sensor scaling and colourmap may vary."
            )

    if prev_meta.get("operating_state") and curr_meta.get("operating_state"):
        if prev_meta["operating_state"].strip().lower() != curr_meta["operating_state"].strip().lower():
            warnings.append(
                "Equipment operating state differs between inspections; load/duty cycle changes affect thermal patterns."
            )

    if prev_meta.get("environmental_conditions") != curr_meta.get("environmental_conditions"):
        if prev_meta.get("environmental_conditions") or curr_meta.get("environmental_conditions"):
            warnings.append(
                "Environmental conditions differ or are only recorded for one inspection."
            )

    if not (prev_meta.get("has_radiometric_data") and curr_meta.get("has_radiometric_data")):
        warnings.append(
            "At least one image lacks calibrated radiometric temperature data. "
            "Differences represent relative pixel intensity changes, NOT physical temperature deltas."
        )

    # Attempt ORB feature-based homography registration
    alignment_status = "not_aligned_fallback_resize"
    registration_quality: Optional[float] = None
    aligned_gray = curr_resized_gray
    aligned_bgr = curr_resized_bgr

    try:
        orb = cv2.ORB_create(nfeatures=800)
        kp1, des1 = orb.detectAndCompute(prev_gray, None)
        kp2, des2 = orb.detectAndCompute(curr_resized_gray, None)
        if des1 is not None and des2 is not None and len(kp1) >= 12 and len(kp2) >= 12:
            bf = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True)
            matches = sorted(bf.match(des1, des2), key=lambda m: m.distance)
            good = matches[: max(12, min(80, len(matches) // 2))]
            if len(good) >= 10:
                src_pts = np.float32([kp2[m.trainIdx].pt for m in good]).reshape(-1, 1, 2)
                dst_pts = np.float32([kp1[m.queryIdx].pt for m in good]).reshape(-1, 1, 2)
                H, inliers = cv2.findHomography(src_pts, dst_pts, cv2.RANSAC, 5.0)
                if H is not None and inliers is not None:
                    inlier_ratio = float(inliers.sum()) / float(len(good))
                    if inlier_ratio >= 0.35:
                        warped_bgr = cv2.warpPerspective(curr_resized_bgr, H, (pw, ph))
                        warped_gray = cv2.cvtColor(warped_bgr, cv2.COLOR_BGR2GRAY)
                        # Only accept homography if it doesn't blank out most of the image
                        non_zero_ratio = float(np.count_nonzero(warped_gray)) / float(warped_gray.size)
                        if non_zero_ratio > 0.7:
                            aligned_bgr = warped_bgr
                            aligned_gray = warped_gray
                            alignment_status = "orb_homography_aligned"
                            registration_quality = round(inlier_ratio, 4)
                        else:
                            warnings.append(
                                "Feature-based alignment warped too much of the frame out of bounds; using unwarped comparison."
                            )
                    else:
                        registration_quality = round(inlier_ratio, 4)
                        warnings.append(
                            f"Low registration inlier ratio ({inlier_ratio:.2f}); viewing angle or distance likely changed."
                        )
    except Exception:
        alignment_status = "registration_error_fallback"

    # Compute intensity difference and SSIM
    abs_diff = cv2.absdiff(aligned_gray, prev_gray)
    signed_diff = aligned_gray.astype(np.float32) - prev_gray.astype(np.float32)
    diff_heatmap = cv2.applyColorMap(abs_diff, cv2.COLORMAP_JET)
    overlay = cv2.addWeighted(prev_bgr, 0.5, aligned_bgr, 0.5, 0)

    try:
        ssim_score = float(ssim(prev_gray, aligned_gray))
    except Exception:
        ssim_score = None

    mae = float(np.mean(abs_diff))
    rmse = float(np.sqrt(np.mean(signed_diff ** 2)))
    max_abs = float(np.max(abs_diff))
    changed_ratio = float(np.mean(abs_diff > 25)) * 100.0

    if ssim_score is not None and ssim_score < 0.4:
        warnings.append(
            f"Structural similarity is low (SSIM={ssim_score:.3f}); images may depict different viewpoints or operating conditions."
        )

    return {
        "alignment_status": alignment_status,
        "registration_quality": registration_quality,
        "diff_bytes": encode_png(diff_heatmap),
        "overlay_bytes": encode_png(overlay),
        "diff_statistics": {
            "ssim": round(ssim_score, 4) if ssim_score is not None else None,
            "mean_abs_intensity_diff": round(mae, 4),
            "rmse_intensity_diff": round(rmse, 4),
            "max_abs_intensity_diff": round(max_abs, 4),
            "mean_signed_intensity_diff": round(float(np.mean(signed_diff)), 4),
            "pixels_changed_gt25_pct": round(changed_ratio, 3),
            "compared_dimensions": {"width": int(pw), "height": int(ph)},
            "units": "pixel intensity (0-255, uncalibrated)",
        },
        "comparability_warnings": warnings,
    }
