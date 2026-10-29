# Expanded vehicle training — October 13, 2026

This stage expanded the sunny-only [first pilot](ua-detrac-pilot.md) to 16 original training recordings spanning sunny, cloudy, night and rainy conditions. A real 20-epoch RTX GPU trial completed on original unmasked images, and both models were compared with confidence thresholds chosen using training recordings only. Pooled F1 improved modestly, while recall and occluded-vehicle recall declined. The candidate is retained offline; the live people/vehicle detector and incident thresholds were not changed.

## Data

Source: [UA-DETRAC authors](https://sites.google.com/view/daweidu/projects/ua-detrac), using the [Kaggle mirror](https://www.kaggle.com/datasets/bratjay/ua-detrac-orig/data), pinned version 2. All selected XML files come from the original **training** annotation folder and their internal sequence identities are verified. The original official 40-recording test set remains unused. Data consists of vehicle boxes, identities, occlusion and weather attributes; it does not supply the incident-event labels needed for accident, fighting, falls, wrong-way, stalled-vehicle or stampede accuracy.

The selection is fixed before this trial's image/model measurements. Each recording supplies 80 evenly spaced labelled images:

| Weather | Training recordings | Development validation recordings |
| --- | --- | --- |
| Sunny | MVI_20011, MVI_20012, MVI_20034, MVI_20035 | MVI_20032, MVI_20033 |
| Cloudy | MVI_40131, MVI_40141, MVI_40152 | MVI_40201 |
| Night | MVI_40962, MVI_40963 | MVI_40981 |
| Rainy | MVI_63521, MVI_63544 | MVI_63525 |

There are **880 training images with 6,444 retained vehicle boxes**, and **400 development validation images with 2,398 retained boxes**: 1,280 images and 8,842 boxes total. Selected original sources (images plus XML) total **120,998,108 bytes**, about 121 MB. The shared source receipts total 151,990,643 bytes, including the first pilot and additional XML inspected during recording selection. All 1,280 prepared image hashes equal the original JPEG hashes. Complete recordings stay together; exact image duplicates across splits are rejected. Recording separation does not establish different locations, and sampled neighbouring frames are correlated. The sunny validation recordings were inspected in the previous pilot, so the expanded validation set is development data, not a fresh final test.

Existing cached sources are checked and reused. Original JPEGs/XML and download receipts stay in `data/detrac/`; the separate expanded manifest and prepared inputs are in `data/detrac-expanded/`. Neither the first pilot manifest nor its reports are overwritten. Exact image lists prevent stale images from being silently included when sample sizes change. Source, prepared-image and label hashes are checked before training.

## Training and exclusions

Vehicle categories are pooled into one vehicle class; person classes are absent from the candidate. Targets truncated by more than 50% are excluded. Unlike the first pilot, expanded training inputs are byte-for-byte copies of the original JPEGs, with **no black masking**.

`edge/detrac_ignore_loss.py` adapts the reviewed Ultralytics 8.4.170 classification loss. Anchors whose centres lie in excluded regions receive no negative classification gradient, except inside retained labelled target rectangles. Positive assignments always retain supervision, including ones whose centres lie outside their target rectangle. Bounding-box/distribution losses retain their ordinary assigned-positive behavior.

Geometry and colour augmentation are disabled. Training uses the dataset's recorded resize/padding transform to map XML exclusion rectangles and verifies that transformed retained boxes agree with the actual batch labels; inconsistent geometry fails closed. A six-real-frame GPU training compatibility check exercised this path, with 2 batches and 2,844 ignored anchor visits. Nine focused checks cover XML/scoring, mask gradients, transform mapping and threshold selection. All 123 Python checks passed after correcting an older teammate-worker test fixture to include the real tracker's preview field. The six-frame check and software tests are not accuracy results.

The full trial starts from the original pinned YOLOv8n COCO weights, freezes the first 10 backbone layers, and uses 20 fixed epochs, AdamW at learning rate 0.001, batch 8, seed 154 and input size 640. It uses the **final-epoch** checkpoint, selected in advance. Ordinary internal Ultralytics validation does not implement these exclusion rules and its mAP is not used for candidate selection or reported as RoadWatch accuracy. The saved checkpoint is a normal portable one-class YOLO model; ignore handling is required during training, not ordinary inference.

## Comparison

Both models are evaluated on the same original images with matching IoU 0.5, confidence floor 0.1, NMS IoU 0.7 and at most 100 predictions. Unmatched predictions whose boxes lie more than 50% within the union of ignored regions are excluded; GT matching happens before exclusion. This is a local pooled-vehicle precision/recall/F1 diagnostic, not official UA-DETRAC AP or PR-MOTA, tracking continuity, anomaly accuracy or a live latency test.

The report also evaluates a fixed confidence grid 0.1–0.9. Each model's threshold maximizes **training-recording F1**, preferring lower confidence on ties. That threshold is then applied to development validation without tuning on validation or official test images. Training-derived threshold results are additional development diagnostics; they do not change the live camera settings.

Results are saved to `storage/detrac-expanded/baseline.json`, `candidate.json` and `comparison.json`. The reports contain recording-level measurements and weather-specific validation measurements, model/data fingerprints, parameters and provenance. Candidate weights/settings are stored under a versioned `artifacts/models/detrac-expanded/` directory. A one-class candidate cannot directly replace the existing branch used for people and multiple vehicle categories.

## Completed results

Training completed in **304.8 seconds**, with 2,200 gradient batches and 8,461,820 ignored-anchor visits. The selected checkpoint is `artifacts/models/detrac-expanded/20261012T185159Z/weights/last.pt` (UTC run name), SHA-256 `d0fe3cea225e8cc0e485169aa21dbef473d9193ebea122ec0dd218e1e8f80c6b`. Manifest SHA-256: `ed3ae424829cf0c748aaad6d020556769edb74400ebb47fe859e12bc0b1b90fa`. The original live-model hash was checked unchanged after training and evaluation.

On all 400 original development validation images / 2,398 retained boxes:

| Fixed confidence 0.1 | Existing detector | Candidate |
| --- | ---: | ---: |
| Precision | 76.0% | 90.9% |
| Recall | 96.0% | 93.4% |
| F1 | 84.8% | 92.1% |
| Matched / unmatched / missed boxes | 2,302 / 727 / 96 | 2,239 / 224 / 159 |

Both models also receive their own threshold selected **only from training recordings**:

| Training-selected confidence | Existing detector (0.3) | Candidate (0.5) |
| --- | ---: | ---: |
| Precision | 92.6% | 95.6% |
| Recall | 90.9% | 89.6% |
| F1 | 91.7% | 92.5% |
| Matched / unmatched / missed boxes | 2,180 / 175 / 218 | 2,148 / 98 / 250 |
| Annotated occluded-vehicle recall (300 boxes) | 63.7% | 54.7% |

The fairer training-calibrated comparison shows a **0.8 percentage-point F1 gain**, with fewer unmatched detections but 32 additional misses. Weather-specific F1 changed from 90.0% to 88.5% cloudy, 94.7% to 99.2% night, 96.8% to 95.7% rainy, and 90.7% to 92.8% sunny. Each non-sunny weather has only one validation recording; these results do not establish weather-wide reliability.

**Decision at the development stage: retain the candidate offline.** The pooled improvement is useful but not universal. Cloudy and occluded performance need work and this candidate has no person or anomaly classes. These percentages are vehicle-detection precision/recall/F1 on development data, not overall anomaly accuracy or calibrated risk probabilities. The subsequent [frozen reserved-recording comparison](ua-detrac-holdout.md) found existing/candidate F1 of 79.4%/69.5% on eight original test recordings, so the candidate remains offline. Thirty-two original test recordings remain reserved.

## Commands

From a PowerShell terminal in the `road-surveillance` folder:

```powershell
# Download/prepare the bounded expanded sample only; cached files are reused.
.\scripts\run_detrac_pilot.ps1 -Expanded -PrepareOnly

# Re-evaluate already downloaded data; no training or camera changes.
.\scripts\run_detrac_pilot.ps1 -Expanded -SkipDownload

# Start a new versioned offline training trial, then compare it.
.\scripts\run_detrac_pilot.ps1 -Expanded -SkipDownload -Train -Epochs 20
```

The wrapper uses the existing verified GPU Python environment even if VS Code activates `.venv-hads`. The original four-recording pilot remains available without `-Expanded`.

The reserved-recording comparison and short-block tracking diagnostic are now complete; they do not support adopting this candidate. Future adoption needs broader training data, an adapter preserving people and categories, and real live performance/regression checks. Separate event-labelled footage is still needed to measure wrong-way/stalled warnings and other incidents. A prototype crowd-risk index is not a calibrated stampede probability.
