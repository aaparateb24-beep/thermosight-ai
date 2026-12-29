from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional, Tuple

import httpx
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.entities import (
    AnomalyResult,
    Equipment,
    ExplainabilityResult,
    ExtractedFeature,
    Inspection,
    InspectionComparison,
)

logger = logging.getLogger(__name__)

DISCLAIMER = "AI-generated summaries are informational and must be reviewed by a qualified engineer."

SYSTEM_PROMPT = """You are ThermoSight AI's engineering inspection assistant.
STRICT GROUNDING RULES:
1. Answer ONLY using the JSON inspection context provided below.
2. NEVER invent temperatures, anomaly scores, dates, equipment IDs, fault diagnoses, or historical changes.
3. If the image lacks radiometric temperature data, explicitly state that absolute temperatures are unavailable.
4. NEVER describe an anomaly score as a fault probability or confirmed equipment failure.
5. If the context does not contain enough information to answer accurately, respond:
   "I do not have sufficient inspection data to answer this accurately."
6. Be concise, technical, and reference exact inspection codes and model versions from the context.
"""


def build_grounding_context(
    db: Session,
    inspection_id: Optional[str] = None,
    equipment_id: Optional[str] = None,
    question: str = "",
) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    """Retrieve structured records directly from the database."""
    ctx: Dict[str, Any] = {}
    sources: List[Dict[str, Any]] = []

    if inspection_id:
        insp = db.query(Inspection).filter(Inspection.id == inspection_id).first()
        if insp:
            eq = insp.equipment
            ctx["equipment"] = {
                "asset_tag": eq.asset_tag,
                "name": eq.name,
                "category": eq.category,
                "location": eq.location,
                "manufacturer": eq.manufacturer,
                "model_number": eq.model_number,
            }
            ctx["inspection"] = {
                "inspection_code": insp.inspection_code,
                "inspection_date": insp.inspection_date.isoformat(),
                "processing_status": insp.processing_status,
                "anomaly_status": insp.anomaly_status,
                "review_status": insp.review_status,
                "camera_device": insp.camera_device,
                "environmental_conditions": insp.environmental_conditions,
                "operating_state": insp.operating_state,
                "notes": insp.notes,
            }
            sources.append(
                {
                    "type": "inspection",
                    "id": insp.id,
                    "label": f"{insp.inspection_code} ({eq.name})",
                }
            )
            if insp.images:
                img = insp.images[-1]
                ctx["image_metadata"] = {
                    "filename": img.original_filename,
                    "dimensions": f"{img.width}x{img.height}",
                    "format": img.image_format,
                    "data_kind": img.data_kind,
                    "has_radiometric_data": img.has_radiometric_data,
                    "temperature_note": (
                        "Absolute temperature measurements are unavailable for this image."
                        if not img.has_radiometric_data
                        else "Radiometric data flagged present."
                    ),
                }
            if insp.extracted_features:
                ef = insp.extracted_features[-1]
                ctx["extracted_features"] = {
                    "statistical": ef.statistical_features,
                    "texture": ef.texture_features,
                    "spatial": ef.spatial_features,
                }
                sources.append({"type": "features", "id": ef.id, "label": "Extracted image features"})
            if insp.anomaly_results:
                ar = insp.anomaly_results[-1]
                ctx["anomaly_result"] = {
                    "model_name": ar.model_name,
                    "model_version": ar.model_version_str,
                    "method": ar.method,
                    "anomaly_score": ar.anomaly_score,
                    "threshold": ar.threshold,
                    "is_flagged": ar.is_flagged,
                    "predicted_label": ar.predicted_label,
                    "class_probabilities": ar.class_probabilities,
                    "interpretation": ar.score_interpretation,
                }
                sources.append(
                    {
                        "type": "anomaly_result",
                        "id": ar.id,
                        "label": f"{ar.model_name} v{ar.model_version_str} (score={ar.anomaly_score})",
                    }
                )
            if insp.explainability_results:
                er = insp.explainability_results[-1]
                ctx["explainability"] = {
                    "method": er.method,
                    "model_used": er.model_used,
                    "summary": er.output_summary,
                    "top_features": (er.feature_attributions or [])[:6],
                    "limitations": er.limitations,
                }
                sources.append(
                    {"type": "explainability", "id": er.id, "label": f"Explanation ({er.method})"}
                )
            if insp.reviews:
                ctx["engineer_reviews"] = [
                    {"status": r.status, "notes": r.notes, "date": r.created_at.isoformat()}
                    for r in insp.reviews[-5:]
                ]

            comps = (
                db.query(InspectionComparison)
                .filter(
                    (InspectionComparison.current_inspection_id == insp.id)
                    | (InspectionComparison.previous_inspection_id == insp.id)
                )
                .order_by(InspectionComparison.created_at.desc())
                .limit(2)
                .all()
            )
            if comps:
                ctx["historical_comparisons"] = [
                    {
                        "alignment_status": c.alignment_status,
                        "registration_quality": c.registration_quality,
                        "diff_statistics": c.diff_statistics,
                        "anomaly_delta": c.anomaly_delta,
                        "warnings": c.comparability_warnings,
                    }
                    for c in comps
                ]
                sources.append(
                    {"type": "comparison", "id": comps[0].id, "label": "Historical comparison"}
                )

    elif equipment_id:
        eq = db.query(Equipment).filter(Equipment.id == equipment_id).first()
        if eq:
            ctx["equipment"] = {
                "asset_tag": eq.asset_tag,
                "name": eq.name,
                "category": eq.category,
                "location": eq.location,
                "inspection_count": len(eq.inspections),
            }
            sources.append({"type": "equipment", "id": eq.id, "label": f"{eq.asset_tag} - {eq.name}"})
            ctx["recent_inspections"] = [
                {
                    "inspection_code": i.inspection_code,
                    "date": i.inspection_date.isoformat(),
                    "anomaly_status": i.anomaly_status,
                    "review_status": i.review_status,
                }
                for i in sorted(eq.inspections, key=lambda x: x.inspection_date, reverse=True)[:10]
            ]

    # Always add pending-review summary if user asks about pending reviews / equipment
    q_low = question.lower()
    if any(k in q_low for k in ("pending", "review", "escalat", "overview", "all equipment", "flag")):
        pending = (
            db.query(Inspection)
            .filter(Inspection.review_status.in_(["pending_review", "escalated"]))
            .order_by(Inspection.inspection_date.desc())
            .limit(15)
            .all()
        )
        ctx["pending_review_inspections"] = [
            {
                "inspection_code": p.inspection_code,
                "equipment_name": p.equipment.name,
                "asset_tag": p.equipment.asset_tag,
                "anomaly_status": p.anomaly_status,
                "review_status": p.review_status,
                "date": p.inspection_date.isoformat(),
            }
            for p in pending
        ]
        if pending:
            sources.append(
                {
                    "type": "query",
                    "id": "pending_reviews",
                    "label": f"{len(pending)} pending/escalated inspection(s)",
                }
            )

    return ctx, sources


def _generate_deterministic_grounded_summary(question: str, ctx: Dict[str, Any]) -> str:
    """
    Strictly grounded offline synthesis used when LLM_PROVIDER=none or no API key is set.
    Never fabricates data; reports only fields present in ctx.
    """
    if not ctx:
        return "I do not have sufficient inspection data to answer this accurately."

    q = question.lower()
    lines: List[str] = []

    if "pending" in q and "pending_review_inspections" in ctx:
        pending = ctx["pending_review_inspections"]
        if not pending:
            lines.append("There are currently no inspections with pending or escalated review status.")
        else:
            lines.append(f"Found {len(pending)} inspection(s) awaiting review or escalated:")
            for p in pending[:10]:
                lines.append(
                    f"- {p['inspection_code']} ({p['equipment_name']}, {p['asset_tag']}) — "
                    f"anomaly_status: {p['anomaly_status']}, review_status: {p['review_status']}"
                )
        lines.append(f"\n_{DISCLAIMER}_")
        return "\n".join(lines)

    if "inspection" not in ctx:
        if "equipment" in ctx:
            eq = ctx["equipment"]
            lines.append(
                f"Equipment **{eq['name']}** (`{eq['asset_tag']}`, {eq['category']}, location: {eq['location']}) "
                f"has {eq['inspection_count']} recorded inspection(s)."
            )
            for r in ctx.get("recent_inspections", [])[:5]:
                lines.append(
                    f"- {r['inspection_code']} ({r['date'][:10]}): {r['anomaly_status']} / {r['review_status']}"
                )
            lines.append(f"\n_{DISCLAIMER}_")
            return "\n".join(lines)
        return "I do not have sufficient inspection data to answer this accurately."

    eq = ctx["equipment"]
    insp = ctx["inspection"]
    lines.append(
        f"**Inspection Summary — {insp['inspection_code']}**\n"
        f"Equipment: {eq['name']} (`{eq['asset_tag']}`), Category: {eq['category']}, Location: {eq['location']}.\n"
        f"Date: {insp['inspection_date'][:19]}Z | Processing: `{insp['processing_status']}` | "
        f"Anomaly status: `{insp['anomaly_status']}` | Review status: `{insp['review_status']}`."
    )

    img = ctx.get("image_metadata")
    if img:
        lines.append(
            f"\n**Image Data:** {img['filename']} ({img['dimensions']}, {img['format']}, kind: `{img['data_kind']}`). "
            f"{img['temperature_note']}"
        )

    if "anomaly_result" in ctx:
        ar = ctx["anomaly_result"]
        lines.append(
            f"\n**Anomaly Analysis:** Model `{ar['model_name']}` v{ar['model_version']} (`{ar['method']}`) "
            f"reported score `{ar['anomaly_score']}` against threshold `{ar['threshold']}` "
            f"(flagged: `{ar['is_flagged']}`, label: `{ar['predicted_label']}`). "
            "Note: an anomaly score is NOT a fault probability or confirmed failure."
        )
    elif "anomaly" in q or "score" in q:
        lines.append("\n**Anomaly Analysis:** No anomaly model inference result is recorded yet for this inspection.")

    if "extracted_features" in ctx:
        st = ctx["extracted_features"].get("statistical", {})
        sp = ctx["extracted_features"].get("spatial", {})
        lines.append(
            f"\n**Key Pixel-Intensity Features (uncalibrated 0-255):** Mean={st.get('mean')}, Std={st.get('std')}, "
            f"P95={st.get('p95')}, Edge density={sp.get('edge_density')}, "
            f"High-intensity connected components={sp.get('connected_component_count')}."
        )

    if "explainability" in ctx:
        er = ctx["explainability"]
        lines.append(f"\n**Explainability ({er['method']}):** {er['summary']}")
        top = er.get("top_features") or []
        if top:
            feat_str = ", ".join(f"{f['feature']} (contrib={f.get('contribution')})" for f in top[:4])
            lines.append(f"Top influential features: {feat_str}.")
        lines.append(f"Limitations: {er['limitations']}")

    if "historical_comparisons" in ctx:
        hc = ctx["historical_comparisons"][0]
        ds = hc.get("diff_statistics", {})
        lines.append(
            f"\n**Historical Comparison:** Alignment=`{hc['alignment_status']}`, "
            f"SSIM={ds.get('ssim')}, Mean abs intensity diff={ds.get('mean_abs_intensity_diff')}, "
            f"Pixels changed >25={ds.get('pixels_changed_gt25_pct')}%."
        )
        if hc.get("warnings"):
            lines.append(f"Comparability warnings: {len(hc['warnings'])} recorded.")

    if "engineer_reviews" in ctx and ctx["engineer_reviews"]:
        latest = ctx["engineer_reviews"][-1]
        lines.append(f"\n**Latest Engineer Note ({latest['status']}):** {latest['notes']}")

    lines.append(f"\n_Mode: Deterministic offline DB summary (no external LLM API key configured). {DISCLAIMER}_")
    return "\n".join(lines)


async def generate_assistant_reply(
    question: str,
    context: Dict[str, Any],
) -> Tuple[str, str]:
    """Call configured LLM provider or fall back cleanly to deterministic grounded summary."""
    provider = (settings.LLM_PROVIDER or "none").lower().strip()
    api_key = settings.LLM_API_KEY.strip()

    if provider == "none" or not api_key:
        return _generate_deterministic_grounded_summary(question, context), "local_grounded_fallback"

    import json
    user_prompt = (
        f"INSPECTION CONTEXT (JSON):\n{json.dumps(context, indent=2, default=str)}\n\n"
        f"ENGINEER QUESTION:\n{question}"
    )

    try:
        timeout = float(settings.LLM_TIMEOUT_SECONDS or 30)
        if provider == "openai":
            base_url = (settings.LLM_BASE_URL or "https://api.openai.com/v1").rstrip("/")
            model = settings.LLM_MODEL or "gpt-4o-mini"
            async with httpx.AsyncClient(timeout=timeout) as client:
                resp = await client.post(
                    f"{base_url}/chat/completions",
                    headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                    json={
                        "model": model,
                        "messages": [
                            {"role": "system", "content": SYSTEM_PROMPT},
                            {"role": "user", "content": user_prompt},
                        ],
                        "temperature": 0.1,
                    },
                )
                resp.raise_for_status()
                data = resp.json()
                text = data["choices"][0]["message"]["content"]
                return f"{text}\n\n_{DISCLAIMER}_", f"openai:{model}"

        if provider == "gemini":
            model = settings.LLM_MODEL or "gemini-2.0-flash"
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
            async with httpx.AsyncClient(timeout=timeout) as client:
                resp = await client.post(
                    url,
                    params={"key": api_key},
                    json={
                        "systemInstruction": {"parts": [{"text": SYSTEM_PROMPT}]},
                        "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
                        "generationConfig": {"temperature": 0.1},
                    },
                )
                resp.raise_for_status()
                data = resp.json()
                text = data["candidates"][0]["content"]["parts"][0]["text"]
                return f"{text}\n\n_{DISCLAIMER}_", f"gemini:{model}"

        if provider == "anthropic":
            model = settings.LLM_MODEL or "claude-3-5-sonnet-latest"
            async with httpx.AsyncClient(timeout=timeout) as client:
                resp = await client.post(
                    "https://api.anthropic.com/v1/messages",
                    headers={
                        "x-api-key": api_key,
                        "anthropic-version": "2023-06-01",
                        "Content-Type": "application/json",
                    },
                    json={
                        "model": model,
                        "max_tokens": 900,
                        "system": SYSTEM_PROMPT,
                        "messages": [{"role": "user", "content": user_prompt}],
                        "temperature": 0.1,
                    },
                )
                resp.raise_for_status()
                data = resp.json()
                text = data["content"][0]["text"]
                return f"{text}\n\n_{DISCLAIMER}_", f"anthropic:{model}"

    except Exception as exc:
        logger.warning("LLM provider '%s' failed (%s); falling back to grounded local summary.", provider, exc)
        fallback = _generate_deterministic_grounded_summary(question, context)
        return (
            f"{fallback}\n\n_(Note: External LLM request failed; displayed grounded database summary instead.)_",
            f"fallback_after_{provider}_error",
        )

    return _generate_deterministic_grounded_summary(question, context), "local_grounded_fallback"
