from __future__ import annotations

import hashlib
import io
import zipfile
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import cv2
import numpy as np
import pandas as pd
from PIL import Image

from app.cv.image_io import ALLOWED_EXTENSIONS, load_image_bgr_and_gray


def inspect_dataset_directory(
    dataset_dir: Path,
    manifest_df: Optional[pd.DataFrame] = None,
) -> Dict[str, Any]:
    """Run real quality checks on a dataset directory."""
    image_files: List[Path] = []
    if manifest_df is not None and "filename" in manifest_df.columns:
        for fname in manifest_df["filename"].dropna().astype(str):
            candidate = (dataset_dir / fname).resolve()
            try:
                candidate.relative_to(dataset_dir.resolve())
                if candidate.is_file():
                    image_files.append(candidate)
            except ValueError:
                continue
    else:
        for p in sorted(dataset_dir.rglob("*")):
            if p.is_file() and p.suffix.lower() in ALLOWED_EXTENSIONS:
                image_files.append(p)

    valid_count = 0
    invalid_files: List[str] = []
    hashes: Dict[str, str] = {}
    duplicate_pairs: List[Tuple[str, str]] = []
    dims_counter: Counter = Counter()
    class_counter: Counter = Counter()
    missing_labels = 0
    missing_metadata = 0
    group_col_present = False
    label_map: Dict[str, str] = {}
    group_map: Dict[str, str] = {}

    if manifest_df is not None:
        group_col_present = any(c in manifest_df.columns for c in ("equipment_id", "group_id", "session_id"))
        for _, row in manifest_df.iterrows():
            fn = str(row.get("filename", "")).strip()
            lbl = row.get("label")
            if pd.isna(lbl) or str(lbl).strip() == "":
                missing_labels += 1
            else:
                label_map[fn] = str(lbl).strip()
            grp = None
            for col in ("equipment_id", "group_id", "session_id"):
                if col in manifest_df.columns and not pd.isna(row.get(col)):
                    grp = str(row.get(col)).strip()
                    break
            if grp:
                group_map[fn] = grp
            else:
                missing_metadata += 1

    for img_path in image_files:
        rel_name = img_path.relative_to(dataset_dir).as_posix()
        try:
            raw = img_path.read_bytes()
            sha = hashlib.sha256(raw).hexdigest()
            if sha in hashes:
                duplicate_pairs.append((hashes[sha], rel_name))
            else:
                hashes[sha] = rel_name
            with Image.open(io.BytesIO(raw)) as im:
                w, h = im.size
                dims_counter[f"{w}x{h}"] += 1
            valid_count += 1
            if rel_name in label_map:
                class_counter[label_map[rel_name]] += 1
            elif manifest_df is None and img_path.parent != dataset_dir:
                class_counter[img_path.parent.name] += 1
        except Exception:
            invalid_files.append(rel_name)

    imbalance_ratio: Optional[float] = None
    if len(class_counter) >= 2:
        counts = list(class_counter.values())
        imbalance_ratio = round(max(counts) / max(1, min(counts)), 2)

    leakage_warning = (
        "No equipment/session group column provided; random splitting may risk leakage across "
        "multiple images from the same asset."
        if not group_col_present
        else None
    )

    return {
        "num_images": valid_count,
        "class_distribution": dict(class_counter),
        "dimension_summary": {
            "unique_dimensions": len(dims_counter),
            "top_dimensions": dict(dims_counter.most_common(10)),
        },
        "quality_report": {
            "valid_images": valid_count,
            "invalid_images": len(invalid_files),
            "invalid_file_samples": invalid_files[:10],
            "duplicate_count": len(duplicate_pairs),
            "duplicate_samples": duplicate_pairs[:5],
            "missing_labels": missing_labels,
            "missing_metadata": missing_metadata,
            "class_imbalance_ratio": imbalance_ratio,
            "has_group_identifier": group_col_present,
            "split_leakage_warning": leakage_warning,
        },
    }


def extract_zip_safely(zip_bytes: bytes, dest_dir: Path) -> None:
    """Safely extract a zip archive preventing zip-slip path traversal."""
    dest = dest_dir.resolve()
    dest.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as zf:
        for member in zf.infolist():
            if member.is_dir():
                continue
            target = (dest / member.filename).resolve()
            try:
                target.relative_to(dest)
            except ValueError as exc:
                raise ValueError("Zip archive contains unsafe path traversal entry.") from exc
            target.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(member) as src, open(target, "wb") as dst:
                dst.write(src.read())


def generate_synthetic_demo_dataset(dest_dir: Path, samples_per_class: int = 36) -> Dict[str, Any]:
    """
    Generate a clearly labeled SYNTHETIC demonstration dataset of motor-like thermal patterns
    for verifying the end-to-end CV/ML/Grad-CAM pipeline when no external thermal dataset
    is uploaded yet. This is NOT real industrial thermal data.
    """
    rng = np.random.default_rng(42)
    dest_dir.mkdir(parents=True, exist_ok=True)
    rows: List[Dict[str, Any]] = []
    width, height = 160, 120

    for label in ("nominal_pattern", "elevated_region_pattern"):
        class_dir = dest_dir / label
        class_dir.mkdir(parents=True, exist_ok=True)
        for i in range(samples_per_class):
            equip_idx = i // 3  # 3 images per simulated asset for group-aware splitting!
            group_id = f"DEMO-{label[:3].upper()}-{equip_idx:02d}"
            # Base ambient gradient + motor housing ellipse
            yy, xx = np.mgrid[0:height, 0:width].astype(np.float32)
            base = 42.0 + 18.0 * np.exp(-(((xx - width * 0.5) ** 2) / (2 * 42.0 ** 2) + ((yy - height * 0.5) ** 2) / (2 * 28.0 ** 2)))
            # Cooling fins stripe texture
            fins = 5.0 * np.sin((yy / 4.0) * np.pi) * ((np.abs(xx - width * 0.5) < 42) & (np.abs(yy - height * 0.5) < 26))
            noise = rng.normal(0, 3.2, size=(height, width))
            field = base + fins + noise

            # Mild asset-specific offset
            field += float(rng.uniform(-4.0, 4.0))
            if label == "elevated_region_pattern":
                cx = width * 0.5 + float(rng.uniform(-22, 22))
                cy = height * 0.5 + float(rng.uniform(-14, 14))
                radius = float(rng.uniform(8.0, 15.0))
                amp = float(rng.uniform(65.0, 115.0))
                hotspot = amp * np.exp(-(((xx - cx) ** 2 + (yy - cy) ** 2) / (2 * radius ** 2)))
                field += hotspot
            else:
                # Occasional mild uniform warm shift on nominal
                if rng.random() > 0.5:
                    field += float(rng.uniform(5.0, 14.0))

            gray = np.clip(field, 0, 255).astype(np.uint8)
            color = cv2.applyColorMap(gray, cv2.COLORMAP_INFERNO)
            fname = f"{label}/{group_id}_{i:03d}.png"
            out_path = dest_dir / fname
            cv2.imwrite(str(out_path), color)
            rows.append(
                {
                    "filename": fname,
                    "label": label,
                    "equipment_id": group_id,
                    "is_synthetic": True,
                }
            )

    manifest_df = pd.DataFrame(rows)
    manifest_path = dest_dir / "manifest.csv"
    manifest_df.to_csv(manifest_path, index=False)
    stats = inspect_dataset_directory(dest_dir, manifest_df)
    stats["manifest_path"] = "manifest.csv"
    return stats
