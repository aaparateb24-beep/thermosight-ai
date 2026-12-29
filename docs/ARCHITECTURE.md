# Architecture

ThermoSight AI separates the frontend SPA and backend REST API cleanly:

```
[ React + TypeScript + Vite SPA ]
          │  REST / JSON + JWT Bearer Auth
          ▼
[ FastAPI Application (backend/app/main.py) ]
  ├── api/routes/         15 modular route controllers
  ├── core/               Settings, bcrypt/JWT, path-traversal guard, LocalStorageBackend
  ├── cv/                 Pillow + OpenCV validation, filtering, ROI, candidate regions, ORB alignment
  ├── ml/                 Feature extraction (stat/GLCM/spatial), dataset QC, sklearn + optional PyTorch
  ├── explainability/     Grad-CAM, autoencoder MSE map, tree importance / linear coef / occlusion
  ├── assistant/          Structured DB context builder + LLM provider abstraction + offline fallback
  └── reporting/          ReportLab PDF report generator
          │
          ▼
[ SQLAlchemy ORM (SQLite local dev / PostgreSQL production) ]  +  [ storage/ filesystem or future S3 ]
```

## Security Controls
- Passwords hashed with `bcrypt` (never stored plaintext).
- JWT tokens verified on protected endpoints; `token` query param allowed strictly for authenticated `<img>` and PDF download links.
- Uploaded files restricted by extension (`.png`, `.jpg`, `.jpeg`, `.tif`, `.tiff`), size (default 25 MB), Pillow verify, dimension limits, and OpenCV decode.
- All file paths resolved through `safe_resolve_path()` to prevent path traversal and zip-slip.
- API keys (`LLM_API_KEY`, `SECRET_KEY`) remain strictly server-side.
