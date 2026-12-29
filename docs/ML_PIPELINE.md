# Machine Learning Pipeline

## Feature Extraction (`app/ml/features.py`)
29 deterministic pixel-intensity features extracted per image:
- **Statistical (16):** mean, median, std, variance, skewness, kurtosis, min, max, p5, p25, p50, p75, p90, p95, p99, IQR.
- **GLCM Texture (5):** contrast, dissimilarity, homogeneity, energy, correlation (`skimage.feature.graycomatrix`, 32 gray levels, distances `[1, 2]`, 4 angles).
- **Spatial (8):** Sobel gradient mean/std/max, Canny edge density, high-intensity region area/ratio, connected-component count, centroid spread.

## Splitting Strategy (`app/ml/trainer.py`)
1. `GroupShuffleSplit` when `equipment_id` / `group_id` / `session_id` exists in `manifest.csv` (prevents asset-level leakage).
2. `StratifiedShuffleSplit` when class labels are present without group IDs.
3. Random split fallback when unlabelled.

## Supported Models
- **Classical (always available via scikit-learn):** Logistic Regression, Random Forest, SVM (RBF/probabilistic), Gradient Boosting, Isolation Forest (unsupervised anomaly scoring).
- **Deep Learning (when PyTorch CPU/GPU is installed):** `ThermalCNN` (3-block Conv2d + BatchNorm + AdaptiveAvgPool with Grad-CAM hook support), `ThermalAutoencoder` (MSE reconstruction error map).

## Evaluation Integrity
- Held-out test split metrics only; training data is never evaluated as test performance.
- ROC-AUC and classification metrics are reported as `null` / `N/A` when ground-truth labels are absent or single-class.
