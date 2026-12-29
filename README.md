# ThermoSight AI

**Multimodal AI-Powered Thermal Inspection & Engineering Intelligence Platform**

ThermoSight AI is an engineering decision-support platform for industrial thermal image inspection, computer vision analysis, classical and deep learning experimentation, explainability, historical inspection comparison, grounded AI summarization, and automated PDF reporting.

> **Important Scientific & Safety Disclaimer:**  
> ThermoSight AI is a research and engineering decision-support prototype. It does **not** provide certified industrial fault diagnosis, confirmed equipment-failure predictions, clinical validation, medical diagnosis, or absolute physical temperature measurements from non-radiometric images.

---

## Key Features

- **Authentication & RBAC:** bcrypt password hashing, JWT bearer auth, Administrator / Engineer / Researcher roles, protected routes.
- **Equipment & Inspection Management:** Full CRUD, asset history, inspection timeline, workflow-status tracking, live database-backed dashboard metrics.
- **Thermal Image Workspace:** Drag-and-drop validated upload (PNG/JPG/JPEG/TIFF), EXIF & radiometric metadata detection, zoom/pan/overlay/side-by-side interactive viewer.
- **OpenCV Processing Lab:** Gaussian/Median/Bilateral filters, CLAHE, histogram equalisation, contrast/brightness, normalisation, ROI extraction, high-intensity candidate-region detection, histograms.
- **Feature Extraction Engine:** Statistical, GLCM texture (`skimage`), and spatial (Sobel/Canny/connected-component) feature extraction with CSV export.
- **Machine Learning Laboratory:** Dataset upload with SHA-256 duplicate & quality checks, group-aware splitting (`GroupShuffleSplit`), Logistic Regression, Random Forest, SVM, Gradient Boosting, Isolation Forest, and optional PyTorch CNN & Convolutional Autoencoder models.
- **Anomaly Detection & Explainability:** Configurable thresholds, candidate-region overlays, Grad-CAM (CNN), reconstruction-error heatmaps (Autoencoder), feature-importance/occlusion attributions (classical ML), and human review notes.
- **Historical Comparison:** ORB feature-based homography registration, SSIM & difference heatmaps, feature deltas, and automated comparability warnings.
- **Grounded AI Assistant:** Provider-abstracted LLM integration (OpenAI / Gemini / Anthropic) with strict database context grounding, source references, and deterministic offline fallback when no API key is configured.
- **Automated PDF Reports:** ReportLab PDF generation including metadata, imagery, regions, features, model provenance, reviews, and disclaimers.

---

## Repository Structure

```
thermosight-ai/
├── frontend/          # React + TypeScript + Vite + Tailwind + Recharts + TanStack Query
├── backend/           # FastAPI + SQLAlchemy + Alembic + OpenCV + scikit-learn + ReportLab
│   ├── app/
│   │   ├── api/       # REST API routes and auth dependencies
│   │   ├── assistant/ # Grounded LLM provider abstraction + offline fallback
│   │   ├── core/      # Config, security (bcrypt/JWT/path-safety), storage abstraction
│   │   ├── cv/        # Image validation, OpenCV processing, ORB registration
│   │   ├── database/  # SQLAlchemy engine, base, init_db
│   │   ├── explainability/ # Grad-CAM, reconstruction maps, feature attribution
│   │   ├── ml/        # Feature extraction, datasets, classical & PyTorch training
│   │   ├── models/    # All 18 normalized relational entities
│   │   ├── reporting/ # ReportLab PDF report builder
│   │   └── schemas/   # Pydantic request/response schemas
│   ├── alembic/       # Database migrations
│   └── tests/         # End-to-end pytest suite
├── storage/           # Local runtime uploads, processed outputs, models, reports
├── docs/              # Architecture, DB schema, API, ML, datasets, testing, deployment
├── docker-compose.yml # PostgreSQL + FastAPI + Nginx/React stack
├── .env.example       # Environment configuration template
└── PROJECT_PROGRESS.md
```

---

## Quick Start (Local Development)

### 1. Backend (FastAPI + SQLite)

```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
# Optional for CNN & Autoencoder deep learning models (CPU build):
# pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu
uvicorn app.main:app --reload --port 8000
```

Interactive OpenAPI docs: `http://localhost:8000/docs`

### 2. Frontend (React + Vite)

```powershell
cd frontend
npm install
npm run dev
```

Open: `http://localhost:5173`

### 3. Docker Compose (PostgreSQL + Backend + Frontend)

```bash
cp .env.example .env
docker compose up --build
```

- Frontend: `http://localhost:3000`
- Backend API: `http://localhost:8000/api/health`

---

## Running Tests

```powershell
# Backend end-to-end suite
cd backend
.venv\Scripts\python.exe -m pytest -v

# Frontend TypeScript & production build check
cd frontend
npm run build
```

---

## Documentation

- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)
- [docs/DATABASE_SCHEMA.md](docs/DATABASE_SCHEMA.md)
- [docs/API_DOCUMENTATION.md](docs/API_DOCUMENTATION.md)
- [docs/ML_PIPELINE.md](docs/ML_PIPELINE.md)
- [docs/DATASET_GUIDE.md](docs/DATASET_GUIDE.md)
- [docs/TESTING.md](docs/TESTING.md)
- [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md)
- [docs/SCIENTIFIC_LIMITATIONS.md](docs/SCIENTIFIC_LIMITATIONS.md)
