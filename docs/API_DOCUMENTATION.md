# API Documentation

Interactive OpenAPI / Swagger documentation is served automatically at `/docs` and ReDoc at `/redoc`.

## Endpoint Summary

- **Health:** `GET /api/health`
- **Auth:** `POST /api/auth/register`, `POST /api/auth/login`, `POST /api/auth/logout`, `GET /api/auth/me`, `PUT /api/auth/me`
- **Users & System:** `GET /api/users`, `PUT /api/users/{id}/role`, `GET /api/users/system-status`
- **Dashboard:** `GET /api/dashboard/summary?granularity=daily|weekly|monthly`
- **Equipment:** `GET/POST /api/equipment`, `GET/PUT/DELETE /api/equipment/{id}`, `GET /api/equipment/{id}/details`
- **Inspections:** `GET/POST /api/inspections`, `GET/PUT /api/inspections/{id}`, `GET/POST /api/inspections/{id}/reviews`
- **Images:** `POST /api/images/upload`, `GET /api/images`, `GET /api/images/{id}`, `GET /api/images/{id}/metadata`, `GET /api/images/{id}/file`
- **Processing Lab:** `POST /api/processing/{image_id}`, `GET /api/processing/image/{image_id}/history`, `GET /api/processing/{job_id}`, `GET /api/processing/{job_id}/results`, `GET /api/processing/{job_id}/output`
- **Features:** `POST /api/features/extract/{image_id}`, `GET /api/features/all`, `GET /api/features/all/export`, `GET /api/features/{inspection_id}`
- **Datasets:** `GET /api/datasets`, `POST /api/datasets/upload`, `POST /api/datasets/generate-demo`, `GET /api/datasets/{id}`
- **ML Laboratory:** `GET /api/ml/capabilities`, `GET /api/ml/models`, `POST /api/ml/train`, `GET /api/ml/experiments`, `GET /api/ml/experiments/{id}`, `POST /api/ml/experiments/{id}/cancel`, `GET /api/ml/evaluation/{model_version_id}`, `POST /api/ml/predict/{image_id}`
- **Anomaly Detection:** `POST /api/anomaly/analyze/{image_id}`, `GET /api/anomaly/{inspection_id}`, `GET /api/anomaly/result/{result_id}/overlay`
- **Explainability:** `POST /api/explainability/generate/{inspection_id}`, `POST /api/explainability/gradcam/{inspection_id}`, `GET /api/explainability/{inspection_id}`, `GET /api/explainability/artifact/{result_id}/{kind}`
- **Comparisons:** `GET/POST /api/comparisons`, `GET /api/comparisons/{id}`, `GET /api/comparisons/{id}/image/{kind}`
- **AI Assistant:** `POST /api/assistant/chat`, `GET /api/assistant/conversations`, `DELETE /api/assistant/conversations/{id}`
- **Reports:** `GET /api/reports`, `POST /api/reports/generate/{inspection_id}`, `GET /api/reports/{id}/download`
