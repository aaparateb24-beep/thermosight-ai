from __future__ import annotations

import hashlib
import io
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

import cv2
import numpy as np
from PIL import Image, ExifTags

ALLOWED_EXTENSIONS = {".png", ".jpg", ".jpeg", ".tif", ".tiff"}
ALLOWED_FORMATS = {"PNG", "JPEG", "TIFF"}
MAX_DIMENSION = 12000
MIN_DIMENSION = 16


class ImageValidationError(ValueError):
    """Raised when an uploaded image fails integrity or safety checks."""


def validate_and_inspect_image(
    data: bytes,
    filename: str,
    max_bytes: int,
    declared_synthetic: bool = False,
) -> Dict[str, Any]:
    if not data:
        raise ImageValidationError("Uploaded file is empty.")
    if len(data) > max_bytes:
        raise ImageValidationError(
            f"File exceeds maximum allowed size of {max_bytes // (1024 * 1024)} MB."
        )

    suffix = Path(filename).suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        raise ImageValidationError(
            f"Unsupported file extension '{suffix}'. Allowed: {', '.join(sorted(ALLOWED_EXTENSIONS))}."
        )

    sha256_hash = hashlib.sha256(data).hexdigest()

    # Pillow validation + metadata extraction
    try:
        with Image.open(io.BytesIO(data)) as pil_img:
            pil_img.verify()
        with Image.open(io.BytesIO(data)) as pil_img:
            img_format = (pil_img.format or "").upper()
            if img_format not in ALLOWED_FORMATS:
                raise ImageValidationError(
                    f"Unsupported image format '{img_format}'. Allowed: PNG, JPEG, TIFF."
                )
            width, height = pil_img.size
            mode = pil_img.mode
            exif_metadata = _extract_exif(pil_img)
            thermal_metadata, has_radiometric = _detect_radiometric_metadata(pil_img, data)
    except ImageValidationError:
        raise
    except Exception as exc:
        raise ImageValidationError(f"Corrupted or unreadable image file: {exc}") from exc

    if width < MIN_DIMENSION or height < MIN_DIMENSION:
        raise ImageValidationError(
            f"Image dimensions ({width}x{height}) are too small. Minimum is {MIN_DIMENSION}x{MIN_DIMENSION}."
        )
    if width > MAX_DIMENSION or height > MAX_DIMENSION:
        raise ImageValidationError(
            f"Image dimensions ({width}x{height}) exceed maximum allowed ({MAX_DIMENSION}x{MAX_DIMENSION})."
        )

    # Confirm OpenCV can decode as well
    arr = np.frombuffer(data, dtype=np.uint8)
    cv_img = cv2.imdecode(arr, cv2.IMREAD_UNCHANGED)
    if cv_img is None:
        raise ImageValidationError("OpenCV failed to decode the uploaded image.")

    channels = 1 if cv_img.ndim == 2 else int(cv_img.shape[2])

    if declared_synthetic:
        data_kind = "synthetic_demo"
        has_radiometric = False
    elif has_radiometric:
        data_kind = "radiometric"
    else:
        data_kind = "color_rendered"

    if not has_radiometric:
        thermal_metadata["availability_note"] = (
            "Absolute temperature measurements are unavailable for this image."
        )

    content_type_map = {
        "PNG": "image/png",
        "JPEG": "image/jpeg",
        "TIFF": "image/tiff",
    }

    return {
        "content_type": content_type_map.get(img_format, "application/octet-stream"),
        "file_size_bytes": len(data),
        "sha256_hash": sha256_hash,
        "width": int(width),
        "height": int(height),
        "channels": channels,
        "image_format": img_format,
        "pil_mode": mode,
        "data_kind": data_kind,
        "has_radiometric_data": bool(has_radiometric),
        "exif_metadata": exif_metadata,
        "thermal_metadata": thermal_metadata,
    }


def _extract_exif(pil_img: Image.Image) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    try:
        raw_exif = pil_img.getexif()
        if not raw_exif:
            return out
        for tag_id, value in raw_exif.items():
            tag_name = ExifTags.TAGS.get(tag_id, str(tag_id))
            if isinstance(value, (bytes, bytearray)):
                continue
            if isinstance(value, (int, float, str, bool)):
                out[str(tag_name)] = value
            elif isinstance(value, tuple):
                out[str(tag_name)] = [
                    float(v) if hasattr(v, "numerator") else str(v) for v in value[:8]
                ]
            else:
                # Handle IFDRational
                try:
                    out[str(tag_name)] = float(value)
                except Exception:
                    out[str(tag_name)] = str(value)[:120]
    except Exception:
        return out
    return out


def _detect_radiometric_metadata(
    pil_img: Image.Image, raw_bytes: bytes
) -> Tuple[Dict[str, Any], bool]:
    info: Dict[str, Any] = {}
    has_radiometric = False

    img_format = (pil_img.format or "").upper()
    mode = pil_img.mode

    # Check for float32/float16 TIFF carrying calibrated temperature arrays
    if img_format == "TIFF" and mode in ("F", "I;16"):
        try:
            arr = np.array(pil_img, dtype=np.float64)
            finite = arr[np.isfinite(arr)]
            if finite.size > 0:
                min_v, max_v = float(finite.min()), float(finite.max())
                desc = str(pil_img.tag_v2.get(270, "")) if hasattr(pil_img, "tag_v2") else ""
                info["tiff_mode"] = mode
                info["raw_min"] = round(min_v, 3)
                info["raw_max"] = round(max_v, 3)
                if "celsius" in desc.lower() or "kelvin" in desc.lower() or "radiometric" in desc.lower():
                    info["description"] = desc[:200]
                    info["unit"] = "K" if "kelvin" in desc.lower() else "C"
                    has_radiometric = True
                elif mode == "F" and -50.0 <= min_v and max_v <= 1500.0:
                    info["note"] = (
                        "32-bit float TIFF detected without explicit unit tag; "
                        "verify calibration scale before interpreting as temperature."
                    )
        except Exception:
            pass

    # Detect embedded FLIR radiometric marker (informational only; full Planck conversion not claimed)
    if b"FLIR\x00" in raw_bytes[:65536]:
        info["flir_marker_detected"] = True
        info["note"] = (
            "FLIR metadata marker detected in file header. Raw Planck radiometric "
            "calibration parsing is not enabled; absolute temperatures are not computed."
        )

    return info, has_radiometric


def load_image_bgr_and_gray(path: Path) -> Tuple[np.ndarray, np.ndarray]:
    """Load an image from disk safely as BGR uint8 and grayscale uint8."""
    data = np.fromfile(str(path), dtype=np.uint8)
    raw = cv2.imdecode(data, cv2.IMREAD_UNCHANGED)
    if raw is None:
        raise ImageValidationError(f"Failed to read image at path.")

    if raw.dtype != np.uint8:
        raw_float = raw.astype(np.float64)
        vmin, vmax = float(np.nanmin(raw_float)), float(np.nanmax(raw_float))
        if vmax > vmin:
            scaled = np.clip((raw_float - vmin) / (vmax - vmin) * 255.0, 0, 255).astype(np.uint8)
        else:
            scaled = np.zeros_like(raw_float, dtype=np.uint8)
        raw = scaled

    if raw.ndim == 2:
        gray = raw
        bgr = cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR)
    elif raw.shape[2] == 4:
        bgr = cv2.cvtColor(raw, cv2.COLOR_BGRA2BGR)
        gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    else:
        bgr = raw[:, :, :3]
        gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)

    return bgr, gray


def encode_png(image: np.ndarray) -> bytes:
    ok, buf = cv2.imencode(".png", image)
    if not ok:
        raise RuntimeError("Failed to encode image as PNG.")
    return buf.tobytes()
