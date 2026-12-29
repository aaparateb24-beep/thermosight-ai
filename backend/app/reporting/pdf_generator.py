from __future__ import annotations

import io
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    Image as RLImage,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


def _safe_rl_image(path: Optional[Path], max_w: float = 2.9 * inch, max_h: float = 2.2 * inch):
    if not path or not path.is_file():
        return None
    try:
        from PIL import Image
        with Image.open(path) as im:
            w, h = im.size
        ratio = min(max_w / max(1, w), max_h / max(1, h))
        return RLImage(str(path), width=w * ratio, height=h * ratio)
    except Exception:
        return None


def generate_inspection_pdf(
    report_code: str,
    equipment: Dict[str, Any],
    inspection: Dict[str, Any],
    image_meta: Optional[Dict[str, Any]],
    original_image_path: Optional[Path],
    processed_image_path: Optional[Path],
    candidate_overlay_path: Optional[Path],
    explain_overlay_path: Optional[Path],
    comparison_diff_path: Optional[Path],
    candidate_regions: List[Dict[str, Any]],
    features: Optional[Dict[str, Any]],
    anomaly: Optional[Dict[str, Any]],
    explainability: Optional[Dict[str, Any]],
    comparison: Optional[Dict[str, Any]],
    reviews: List[Dict[str, Any]],
) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=0.6 * inch,
        rightMargin=0.6 * inch,
        topMargin=0.55 * inch,
        bottomMargin=0.55 * inch,
        title=f"ThermoSight AI Report {report_code}",
    )

    styles = getSampleStyleSheet()
    navy = colors.HexColor("#0f172a")
    cyan = colors.HexColor("#0284c7")
    muted = colors.HexColor("#475569")
    border = colors.HexColor("#cbd5e1")
    bg_light = colors.HexColor("#f1f5f9")

    title_style = ParagraphStyle("TSTitle", parent=styles["Heading1"], textColor=navy, fontSize=18, spaceAfter=2)
    sub_style = ParagraphStyle("TSSub", parent=styles["Normal"], textColor=cyan, fontSize=9, spaceAfter=12)
    h2_style = ParagraphStyle("TSH2", parent=styles["Heading2"], textColor=navy, fontSize=12, spaceBefore=12, spaceAfter=6)
    body_style = ParagraphStyle("TSBody", parent=styles["Normal"], textColor=colors.HexColor("#1e293b"), fontSize=9, leading=12)
    small_style = ParagraphStyle("TSSmall", parent=styles["Normal"], textColor=muted, fontSize=7.5, leading=10)

    story: List[Any] = []

    # 1. Header / Branding
    story.append(Paragraph("THERMOSIGHT AI — Thermal Inspection Report", title_style))
    gen_ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    story.append(
        Paragraph(
            f"Report ID: <b>{report_code}</b> &nbsp;|&nbsp; Inspection ID: <b>{inspection.get('inspection_code')}</b> "
            f"&nbsp;|&nbsp; Generated: {gen_ts}",
            sub_style,
        )
    )

    def _kv_table(rows: List[List[str]]) -> Table:
        t = Table(rows, colWidths=[1.9 * inch, 5.1 * inch])
        t.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), bg_light),
                    ("TEXTCOLOR", (0, 0), (0, -1), navy),
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                    ("GRID", (0, 0), (-1, -1), 0.5, border),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 6),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        return t

    # 2. Equipment Information
    story.append(Paragraph("1. Equipment Information", h2_style))
    story.append(
        _kv_table(
            [
                ["Asset Tag", str(equipment.get("asset_tag", "—"))],
                ["Equipment Name", str(equipment.get("name", "—"))],
                ["Category", str(equipment.get("category", "—"))],
                ["Manufacturer / Model", f"{equipment.get('manufacturer') or '—'} / {equipment.get('model_number') or '—'}"],
                ["Location", str(equipment.get("location", "—"))],
            ]
        )
    )

    # 3. Inspection Information
    story.append(Paragraph("2. Inspection Information", h2_style))
    insp_rows = [
        ["Inspection Code", str(inspection.get("inspection_code", "—"))],
        ["Inspection Date", str(inspection.get("inspection_date", "—"))],
        ["Processing Status", str(inspection.get("processing_status", "—"))],
        ["Anomaly Status (Workflow)", str(inspection.get("anomaly_status", "—"))],
        ["Human Review Status", str(inspection.get("review_status", "—"))],
        ["Camera / Device", str(inspection.get("camera_device") or "Not recorded")],
        ["Operating State", str(inspection.get("operating_state") or "Not recorded")],
        ["Environmental Conditions", str(inspection.get("environmental_conditions") or "Not recorded")],
        ["Inspection Notes", str(inspection.get("notes") or "—")],
    ]
    if image_meta:
        temp_str = (
            "Calibrated radiometric flag detected"
            if image_meta.get("has_radiometric_data")
            else "Absolute temperature measurements are unavailable for this image."
        )
        insp_rows.append(["Image Metadata", f"{image_meta.get('original_filename')} ({image_meta.get('width')}x{image_meta.get('height')}, {image_meta.get('image_format')}, {image_meta.get('data_kind')})"])
        insp_rows.append(["Temperature Scale", temp_str])
    story.append(_kv_table(insp_rows))

    # 4. Thermal Images (Original, Processed, Candidate Regions)
    img_cells: List[Any] = []
    orig_el = _safe_rl_image(original_image_path, 2.2 * inch, 1.8 * inch)
    proc_el = _safe_rl_image(processed_image_path, 2.2 * inch, 1.8 * inch)
    cand_el = _safe_rl_image(candidate_overlay_path, 2.2 * inch, 1.8 * inch)
    if orig_el or proc_el or cand_el:
        story.append(Paragraph("3. Thermal Imagery & Processing Visualisations", h2_style))
        headers = []
        row_imgs = []
        if orig_el:
            headers.append(Paragraph("<b>Original Uploaded Image</b>", small_style))
            row_imgs.append(orig_el)
        if proc_el:
            headers.append(Paragraph("<b>Processed Output</b>", small_style))
            row_imgs.append(proc_el)
        if cand_el:
            headers.append(Paragraph("<b>Candidate High-Intensity Regions</b>", small_style))
            row_imgs.append(cand_el)
        img_tbl = Table([row_imgs, headers], colWidths=[2.33 * inch] * len(row_imgs))
        img_tbl.setStyle(TableStyle([("ALIGN", (0, 0), (-1, -1), "CENTER"), ("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
        story.append(img_tbl)

    # 5. Candidate Regions Table
    if candidate_regions:
        story.append(Paragraph("4. High-Intensity Candidate Regions", h2_style))
        reg_rows = [["ID", "Area (px)", "Centroid", "Mean Intensity", "Max Intensity", "Rel. Z-Score"]]
        for r in candidate_regions[:10]:
            reg_rows.append(
                [
                    f"R{r.get('region_id')}",
                    str(r.get("area_px")),
                    f"({r.get('centroid', {}).get('x')}, {r.get('centroid', {}).get('y')})",
                    str(r.get("mean_intensity")),
                    str(r.get("max_intensity")),
                    str(r.get("relative_z_score")),
                ]
            )
        rt = Table(reg_rows, colWidths=[0.6 * inch, 1.0 * inch, 1.3 * inch, 1.4 * inch, 1.3 * inch, 1.4 * inch])
        rt.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), navy),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("GRID", (0, 0), (-1, -1), 0.5, border),
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ]
            )
        )
        story.append(rt)

    # 6. Extracted Features
    if features:
        story.append(Paragraph("5. Image Statistics & Extracted Features (Pixel Intensity 0-255)", h2_style))
        st = features.get("statistical_features", {})
        tx = features.get("texture_features", {})
        sp = features.get("spatial_features", {})
        story.append(
            _kv_table(
                [
                    ["Statistical", f"mean={st.get('mean')}, median={st.get('median')}, std={st.get('std')}, min={st.get('min')}, max={st.get('max')}, p95={st.get('p95')}, skew={st.get('skewness')}"],
                    ["GLCM Texture", f"contrast={tx.get('contrast')}, dissimilarity={tx.get('dissimilarity')}, homogeneity={tx.get('homogeneity')}, energy={tx.get('energy')}, correlation={tx.get('correlation')}"],
                    ["Spatial", f"grad_mean={sp.get('gradient_magnitude_mean')}, edge_density={sp.get('edge_density')}, connected_components={sp.get('connected_component_count')}, high_area_ratio={sp.get('high_intensity_area_ratio')}"],
                ]
            )
        )

    # 7. Anomaly & Model Provenance
    story.append(Paragraph("6. Model Inference & Anomaly Analysis", h2_style))
    if anomaly:
        story.append(
            _kv_table(
                [
                    ["Model Name / Version", f"{anomaly.get('model_name')} v{anomaly.get('model_version_str')}"],
                    ["Method", str(anomaly.get("method"))],
                    ["Anomaly Score / Threshold", f"{anomaly.get('anomaly_score')} / threshold={anomaly.get('threshold')}"],
                    ["Flagged / Label", f"{anomaly.get('is_flagged')} ({anomaly.get('predicted_label')})"],
                    ["Inference Time", f"{anomaly.get('inference_time_ms')} ms"],
                    ["Score Interpretation", str(anomaly.get("score_interpretation"))],
                ]
            )
        )
    else:
        story.append(Paragraph("No model inference or anomaly analysis recorded for this inspection.", body_style))

    # 8. Explainability
    if explainability:
        story.append(Paragraph("7. Explainability Summary", h2_style))
        story.append(Paragraph(f"<b>Method:</b> {explainability.get('method')} | <b>Model:</b> {explainability.get('model_used')} v{explainability.get('model_version_str')}", body_style))
        story.append(Paragraph(str(explainability.get("output_summary", "")), body_style))
        exp_el = _safe_rl_image(explain_overlay_path, 2.8 * inch, 2.1 * inch)
        if exp_el:
            story.append(Spacer(1, 6))
            story.append(exp_el)
        if explainability.get("feature_attributions"):
            fa_rows = [["Feature", "Value", "Z-Score", "Contribution"]]
            for fa in explainability["feature_attributions"][:8]:
                fa_rows.append([str(fa.get("feature")), str(fa.get("value")), str(fa.get("z_score")), str(fa.get("contribution"))])
            fat = Table(fa_rows, colWidths=[3.0 * inch, 1.3 * inch, 1.3 * inch, 1.4 * inch])
            fat.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), bg_light),
                        ("FONTSIZE", (0, 0), (-1, -1), 7.8),
                        ("GRID", (0, 0), (-1, -1), 0.5, border),
                    ]
                )
            )
            story.append(Spacer(1, 4))
            story.append(fat)
        story.append(Paragraph(f"<i>Limitations: {explainability.get('limitations')}</i>", small_style))

    # 9. Historical Comparison
    if comparison:
        story.append(Paragraph("8. Historical Inspection Comparison", h2_style))
        ds = comparison.get("diff_statistics", {})
        story.append(
            _kv_table(
                [
                    ["Alignment Status", f"{comparison.get('alignment_status')} (quality={comparison.get('registration_quality')})"],
                    ["SSIM / Mean Abs Diff", f"SSIM={ds.get('ssim')} | MAE={ds.get('mean_abs_intensity_diff')} | Pixels >25={ds.get('pixels_changed_gt25_pct')}%"],
                    ["Warnings", "; ".join(comparison.get("comparability_warnings") or ["None"])],
                ]
            )
        )
        diff_el = _safe_rl_image(comparison_diff_path, 3.0 * inch, 2.1 * inch)
        if diff_el:
            story.append(Spacer(1, 6))
            story.append(diff_el)

    # 10. Engineer Reviews
    story.append(Paragraph("9. Engineer Review Notes", h2_style))
    if reviews:
        rev_rows = [["Date", "Reviewer", "Status", "Notes"]]
        for rv in reviews:
            rev_rows.append([str(rv.get("date", ""))[:19], str(rv.get("reviewer") or "Engineer"), str(rv.get("status")), str(rv.get("notes"))])
        rvt = Table(rev_rows, colWidths=[1.3 * inch, 1.3 * inch, 1.1 * inch, 3.3 * inch])
        rvt.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), bg_light),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("GRID", (0, 0), (-1, -1), 0.5, border),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ]
            )
        )
        story.append(rvt)
    else:
        story.append(Paragraph("No engineer review notes recorded yet.", body_style))

    # 11. Limitations & Disclaimer
    story.append(Spacer(1, 14))
    story.append(Paragraph("10. Scientific Limitations & Disclaimer", h2_style))
    story.append(
        Paragraph(
            "ThermoSight AI is an industrial thermal-image research and decision-support prototype. "
            "It does NOT provide certified industrial fault diagnosis, confirmed equipment failure predictions, "
            "or medical/clinical validation. Anomaly scores represent statistical divergence relative to a model's "
            "reference dataset and MUST NOT be interpreted as probabilities of equipment failure. Unless calibrated "
            "radiometric temperature data is explicitly verified, all intensity values reflect 0-255 pixel values "
            "rather than physical temperatures. All findings must be reviewed by a qualified engineer.",
            small_style,
        )
    )

    doc.build(story)
    return buf.getvalue()
