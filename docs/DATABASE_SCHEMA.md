# Database Schema

All 18 normalized relational entities are defined in `backend/app/models/entities.py` using SQLAlchemy 2.0 `Mapped` columns with UUID string primary keys (`String(36)`), timezone-aware timestamps (`TimestampMixin`), foreign-key cascades, and composite indexes.

1. `users` — Accounts, hashed password, role (`administrator`/`engineer`/`researcher`), active status.
2. `equipment` — Asset tag (unique), name, category, location, manufacturer, model, assigned engineer.
3. `inspections` — Inspection code (unique), equipment FK, engineer FK, processing/anomaly/review workflow states, camera/environment/operating metadata.
4. `thermal_images` — Storage key, SHA-256 hash, dimensions, channels, format, `data_kind`, `has_radiometric_data`, EXIF & thermal metadata JSON.
5. `image_processing_jobs` — Operation, parameters JSON, output & overlay keys, result summary, duration ms.
6. `extracted_features` — Statistical, GLCM texture, spatial feature dicts, flat vector, 256-bin histogram.
7. `datasets` — Provenance (source, licence, `is_synthetic`, `has_radiometric_temp`), manifest key, class distribution, quality report JSON.
8. `ml_models` — Logical model registry entry (`model_type`, `task_type`).
9. `model_versions` — Artifact key, size bytes, feature names, class labels, hyperparameters, dataset FK, hardware info, avg inference ms.
10. `training_experiments` — Live training status, progress %, epochs, history JSON, logs, cancellation flag.
11. `evaluation_results` — Split name, sample count, ground-truth flag, accuracy/precision/recall/F1/ROC-AUC, confusion matrix, ROC & PR curves.
12. `anomaly_results` — Score, threshold, flagged status, label, probabilities, candidate regions, interpretation note, overlay key.
13. `explainability_results` — Method (`gradcam`, `autoencoder_error_map`, `feature_importance`, `occlusion_sensitivity`), heatmap/overlay keys, attributions, limitations.
14. `inspection_comparisons` — Previous/current inspections & images, alignment status, registration quality, diff/overlay keys, diff stats, feature deltas, anomaly delta, warnings.
15. `assistant_conversations` — User FK, optional inspection/equipment scope.
16. `assistant_messages` — Role, content, provider used, source references JSON.
17. `inspection_reports` — Report code, inspection FK, PDF storage key, size, model summary.
18. `engineer_reviews` — Inspection FK, reviewer FK, workflow status, notes.

Binary files (images, model artifacts, PDFs) are stored outside the database under `storage/`.
