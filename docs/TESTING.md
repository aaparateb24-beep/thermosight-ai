# Testing & Quality Assurance

## Automated Backend End-to-End Test Suite
Location: `backend/tests/test_api_e2e.py`

Covers:
1. Health check & unauthenticated access blocking (401).
2. Registration, login, JWT `/auth/me`.
3. Equipment creation.
4. Multiple inspections on the same asset.
5. Rejection of corrupted/invalid image uploads (400).
6. Valid upload validation, SHA-256, non-radiometric flag.
7. OpenCV CLAHE & percentile hotspot candidate-region detection.
8. Feature extraction (statistical, GLCM, spatial) & CSV export.
9. Synthetic demo dataset generation with provenance metadata.
10. Background Random Forest training with held-out evaluation.
11. Anomaly analysis with trained model artifact.
12. Explainability generation (feature attributions).
13. Historical inspection comparison with comparability warnings.
14. Grounded AI assistant summary (offline fallback verifying exact inspection code & temperature unavailability).
15. Engineer human review persistence.
16. ReportLab PDF report generation & valid `%PDF` download.
17. Live dashboard metric aggregation from DB.

## Run Commands
```powershell
# Backend
cd backend
.venv\Scripts\python.exe -m pytest -v

# Frontend
cd frontend
npm run build
```
