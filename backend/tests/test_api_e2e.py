import pytest
from io import BytesIO
import time
import cv2
import numpy as np
from fastapi.testclient import TestClient

from app.main import app


def _make_thermal_png(with_hotspot: bool = False, width: int = 160, height: int = 120) -> bytes:
    yy, xx = np.mgrid[0:height, 0:width].astype(np.float32)
    field = 45.0 + 20.0 * np.exp(-(((xx - width * 0.5) ** 2) / (2 * 40.0 ** 2) + ((yy - height * 0.5) ** 2) / (2 * 28.0 ** 2)))
    if with_hotspot:
        field += 120.0 * np.exp(-(((xx - width * 0.62) ** 2 + (yy - height * 0.48) ** 2) / (2 * 12.0 ** 2)))
    gray = np.clip(field, 0, 255).astype(np.uint8)
    color = cv2.applyColorMap(gray, cv2.COLORMAP_INFERNO)
    ok, buf = cv2.imencode(".png", color)
    assert ok
    return buf.tobytes()


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_full_end_to_end_workflow(client):
    # 1. Register & login
    email = f"qa_{int(time.time())}@thermosight-ai.com"
    reg = client.post(
        "/api/auth/register",
        json={
            "email": email,
            "full_name": "QA Reliability Engineer",
            "password": "StrongPassword123!",
            "role": "engineer",
            "department": "QA",
        },
    )
    assert reg.status_code == 201, reg.text
    token = reg.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    me = client.get("/api/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["email"] == email

    # Unauthenticated check
    unauth = client.get("/api/equipment")
    assert unauth.status_code == 401

    # 2. Register equipment
    tag = f"MTR-QA-{int(time.time()) % 100000}"
    eq_r = client.post(
        "/api/equipment",
        headers=headers,
        json={
            "asset_tag": tag,
            "name": "QA Induction Motor",
            "category": "electric_motor",
            "manufacturer": "Siemens",
            "model_number": "1LA7",
            "location": "Test Bay 1",
        },
    )
    assert eq_r.status_code == 201, eq_r.text
    eq_id = eq_r.json()["id"]

    # 3. Create two inspections (baseline + current)
    insp1_r = client.post(
        "/api/inspections",
        headers=headers,
        json={
            "equipment_id": eq_id,
            "camera_device": "TestCam-A",
            "operating_state": "Full load",
            "environmental_conditions": "24C indoor",
            "notes": "Baseline synthetic test inspection",
        },
    )
    assert insp1_r.status_code == 201
    insp1_id = insp1_r.json()["id"]

    insp2_r = client.post(
        "/api/inspections",
        headers=headers,
        json={
            "equipment_id": eq_id,
            "camera_device": "TestCam-A",
            "operating_state": "Full load",
            "environmental_conditions": "24C indoor",
            "notes": "Follow-up synthetic test with elevated region",
        },
    )
    assert insp2_r.status_code == 201
    insp2_id = insp2_r.json()["id"]

    # 4. Reject invalid image upload
    bad_up = client.post(
        "/api/images/upload",
        headers=headers,
        data={"inspection_id": insp1_id},
        files={"file": ("bad.png", b"not-a-real-image", "image/png")},
    )
    assert bad_up.status_code == 400

    # 5. Upload valid synthetic images
    img1_bytes = _make_thermal_png(with_hotspot=False)
    up1 = client.post(
        "/api/images/upload",
        headers=headers,
        data={"inspection_id": insp1_id, "declared_synthetic": "true"},
        files={"file": ("motor_baseline.png", img1_bytes, "image/png")},
    )
    assert up1.status_code == 201, up1.text
    img1_id = up1.json()["id"]
    assert up1.json()["has_radiometric_data"] is False
    assert up1.json()["data_kind"] == "synthetic_demo"

    img2_bytes = _make_thermal_png(with_hotspot=True)
    up2 = client.post(
        "/api/images/upload",
        headers=headers,
        data={"inspection_id": insp2_id, "declared_synthetic": "true"},
        files={"file": ("motor_elevated.png", img2_bytes, "image/png")},
    )
    assert up2.status_code == 201, up2.text
    img2_id = up2.json()["id"]

    # 6. Run CV processing (CLAHE + Hotspot candidates + ROI)
    p_clahe = client.post(
        f"/api/processing/{img2_id}",
        headers=headers,
        json={"operation": "clahe", "parameters": {"clip_limit": 2.5, "tile_grid_size": 8}},
    )
    assert p_clahe.status_code == 201, p_clahe.text
    assert p_clahe.json()["status"] == "completed"

    p_hs = client.post(
        f"/api/processing/{img2_id}",
        headers=headers,
        json={"operation": "hotspot_candidates", "parameters": {"method": "percentile", "percentile": 92, "min_area": 30}},
    )
    assert p_hs.status_code == 201, p_hs.text
    assert p_hs.json()["result_summary"]["candidate_count"] >= 1

    # 7. Extract features & export CSV
    f_r = client.post(f"/api/features/extract/{img2_id}", headers=headers)
    assert f_r.status_code == 201
    assert "mean" in f_r.json()["statistical_features"]
    assert "contrast" in f_r.json()["texture_features"]

    csv_r = client.get("/api/features/all/export", headers=headers)
    assert csv_r.status_code == 200
    assert "stat_mean" in csv_r.text

    # 8. Generate synthetic demo dataset & train Random Forest
    ds_r = client.post(
        "/api/datasets/generate-demo",
        headers=headers,
        json={"name": f"QA Synthetic Demo {tag}", "version": "1.0.0", "samples_per_class": 18},
    )
    assert ds_r.status_code == 201, ds_r.text
    ds_id = ds_r.json()["id"]
    assert ds_r.json()["is_synthetic"] is True

    tr_r = client.post(
        "/api/ml/train",
        headers=headers,
        json={
            "experiment_name": "QA RF Run",
            "dataset_id": ds_id,
            "model_name": f"QA-RF-{tag}",
            "model_type": "random_forest",
            "hyperparameters": {"n_estimators": 40, "test_size": 0.25},
        },
    )
    assert tr_r.status_code == 202, tr_r.text
    exp_id = tr_r.json()["id"]
    mv_id = tr_r.json()["model_version_id"]

    # Poll training completion (fast on 36 small images)
    status_val = "queued"
    for _ in range(45):
        poll = client.get(f"/api/ml/experiments/{exp_id}", headers=headers).json()
        status_val = poll["status"]
        if status_val in ("completed", "failed", "cancelled"):
            break
        time.sleep(0.5)
    assert status_val == "completed", f"Training ended with status={status_val}: {poll.get('error_message')}"

    # 9. Anomaly analysis using the trained model
    an_r = client.post(
        f"/api/anomaly/analyze/{img2_id}",
        headers=headers,
        json={"model_version_id": mv_id, "include_candidate_regions": True},
    )
    assert an_r.status_code == 201, an_r.text
    assert an_r.json()["model_version_id"] == mv_id

    # 10. Explainability
    ex_r = client.post(
        f"/api/explainability/generate/{insp2_id}",
        headers=headers,
        json={"model_version_id": mv_id},
    )
    assert ex_r.status_code == 201, ex_r.text
    assert len(ex_r.json()["feature_attributions"]) > 0

    # 11. Historical comparison
    cmp_r = client.post(
        "/api/comparisons",
        headers=headers,
        json={
            "equipment_id": eq_id,
            "previous_inspection_id": insp1_id,
            "current_inspection_id": insp2_id,
        },
    )
    assert cmp_r.status_code == 201, cmp_r.text
    assert len(cmp_r.json()["comparability_warnings"]) >= 1

    # 12. Grounded AI Assistant (offline fallback mode)
    chat_r = client.post(
        "/api/assistant/chat",
        headers=headers,
        json={"message": "Summarise this inspection.", "inspection_id": insp2_id},
    )
    assert chat_r.status_code == 200, chat_r.text
    assert insp2_r.json()["inspection_code"] in chat_r.json()["content"]
    assert "unavailable" in chat_r.json()["content"].lower()

    # 13. Add engineer review
    rev_r = client.post(
        f"/api/inspections/{insp2_id}/reviews",
        headers=headers,
        json={"status": "reviewed", "notes": "Verified elevated region for scheduled follow-up."},
    )
    assert rev_r.status_code == 201

    # 14. Generate PDF report
    rep_r = client.post(f"/api/reports/generate/{insp2_id}", headers=headers, json={})
    assert rep_r.status_code == 201, rep_r.text
    rep_id = rep_r.json()["id"]
    dl_r = client.get(f"/api/reports/{rep_id}/download", headers=headers)
    assert dl_r.status_code == 200
    assert dl_r.content[:4] == b"%PDF"

    # 15. Dashboard reflects live data
    dash_r = client.get("/api/dashboard/summary?granularity=daily", headers=headers)
    assert dash_r.status_code == 200
    assert dash_r.json()["metrics"]["total_equipment"] >= 1
    assert dash_r.json()["metrics"]["total_inspections"] >= 2
    assert dash_r.json()["metrics"]["total_reports"] >= 1
