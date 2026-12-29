# Dataset Guide

## Uploading Real Datasets
Upload a `.zip` archive via **Datasets → Upload Documented Dataset**. You must record:
- Name & version
- Original source / citation
- Licence information
- Whether the dataset is synthetic
- Whether calibrated radiometric temperature values exist

### Recommended Structure
```
dataset.zip
├── manifest.csv     # columns: filename, label, equipment_id (recommended)
├── class_a/
│   ├── img_001.png
│   └── img_002.png
└── class_b/
    └── img_003.png
```
If `manifest.csv` is omitted, subdirectory names are used as class labels and a leakage warning is recorded because no group identifier is available.

## Quality Checks
Automatically executed on upload:
- Corrupt/unreadable file count
- Exact duplicate detection (SHA-256)
- Dimension distribution
- Missing labels / missing group metadata
- Class imbalance ratio

## Synthetic Demo Dataset
Clicking **Generate Synthetic Demo Dataset** creates a clearly labeled (`is_synthetic=True`) motor-pattern dataset with 3 images per simulated asset ID (`DEMO-*`) solely to verify software execution end-to-end. Do not interpret metrics from synthetic images as real industrial accuracy.
