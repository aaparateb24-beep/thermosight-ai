# Scientific Limitations

1. **Not Certified Diagnosis:** ThermoSight AI is a research and engineering decision-support prototype. It does not provide certified industrial fault diagnosis, safety-critical shutdown decisions, clinical validation, or medical diagnosis.
2. **Non-Radiometric Pixel Intensities:** Ordinary PNG/JPEG/TIFF thermal-rendered exports represent colourmapped pixel intensities (0–255), **not** calibrated physical temperatures (°C/K). When radiometric calibration is absent, the platform explicitly states *"Absolute temperature measurements are unavailable for this image."*
3. **Anomaly Scores ≠ Fault Probabilities:** Isolation Forest decision scores, autoencoder reconstruction MSE, and classifier outputs measure divergence relative to a specific training dataset. High scores never prove equipment failure.
4. **Candidate Regions:** Threshold-based OpenCV detections are labeled *"High-intensity candidate regions"*, because reflections, emissivity changes, ambient sunlight, and load shifts can produce bright regions without actual faults.
5. **Historical Comparability:** Changes in viewing angle, distance, camera model, colourmap scaling, ambient weather, or equipment load invalidate naive pixel differences. Comparability warnings are automatically generated when metadata or SSIM indicate mismatch.
6. **Explainability Caveats:** Grad-CAM highlights coarse convolutional activations and feature attributions reflect statistical correlations inside the feature space — neither proves physical root cause.
7. **Synthetic Demo Data:** The optional built-in demo dataset exists solely to test software execution and carries no validity for real-world plant equipment.
