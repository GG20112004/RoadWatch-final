# UA-DETRAC vehicle pilot — October 12, 2026

We downloaded a small labelled subset, measured the existing vehicle detector, and completed a real 20-epoch GPU fine-tuning trial. The trial did not improve the combined precision/recall measure on original validation images, so its checkpoint was retained offline. No live model, alarm threshold, camera setting or incident database was changed.

## Data and provenance

Source: [Kaggle UA-DETRAC mirror](https://www.kaggle.com/datasets/bratjay/ua-detrac-orig/data), dataset `bratjay/ua-detrac-orig`, pinned version **2**. The listed full mirror is 11,509,140,974 bytes; the pilot downloaded only **18,032,755 bytes**, approximately 18 MB. Public single-file downloads required no account credentials. The mirror lists its license as Unknown; provenance is recorded without assuming a broader permission than the original dataset supplies.

The [authors' dataset page](https://sites.google.com/view/daweidu/projects/ua-detrac) and [paper](https://faculty.ucmerced.edu/mhyang/papers/cviu2020_detrac.pdf) describe a vehicle detection/tracking benchmark: 100 sequences, over 140,000 frames and 1.21 million annotated vehicle boxes. Its original split has 60 training and 40 test sequences. It does not supply event labels for the accident, stalled-vehicle, wrong-way, fighting, fall or stampede classifiers we want to evaluate.

This pilot uses four sequences from the **original training set**, with 40 evenly spaced frames per complete recording:

| Local role | Recordings | Images | Retained vehicle boxes |
| --- | --- | ---: | ---: |
| Training | MVI_20011, MVI_20012 | 80 | 812 |
| Development validation | MVI_20032, MVI_20033 | 80 | 416 |

The original test set was not used. Nearby frames are correlated; recording separation does not prove independence of cameras or locations. This is a development pilot, not a representative held-out benchmark. Frame IDs, original track IDs, vehicle categories, occlusion flags, exclusion regions, sequence attributes and SHA-256 fingerprints are retained in `data/detrac/manifest.json`. Individual source download receipts are in `data/detrac/source-receipts.json`.

## Preparation and scoring

`edge/prepare_detrac.py` bounds individual downloads, pins the dataset version, checks XML sequence identities, rejects invalid labels, checks JPEG decoding/dimensions, and records hashes. XML car/bus/van/others boxes are pooled into one **vehicle** class for this trial. Original category/track information remains in the manifest. Boxes are clipped to the image, and targets with truncation greater than 50% are excluded. The labels are converted to YOLO format in `data/detrac/yolo/`.

YOLO's text-label format does not express ignored areas. Prepared training/validation images therefore black-mask excluded regions while preserving all retained target boxes. Original downloaded images remain intact. Every baseline/candidate comparison below runs on those **original unmasked images**, rather than the easier masked preparation images.

The existing model is the pinned `artifacts/models/road_objects_yolov8n.pt`. COCO car/motorcycle/bus/truck predictions are pooled for vehicle scoring. People/bicycles are excluded from this measurement. Both models use input size 640, confidence 0.1, NMS IoU 0.7 and at most 100 predictions. This measures detector outputs before ByteTrack's confirmation; it does not measure the tracker's accuracy or complete live behavior.

Predictions are matched in descending confidence order, one-to-one, at IoU >=0.5. A second box around one labelled vehicle cannot count as a second correct detection. Unmatched predictions with more than 50% of their area inside the union of ignored regions are excluded. This is a documented local diagnostic, **not official UA-DETRAC AP or PR-MOTA**. No object-level true-negative count or overall accuracy is claimed.

## Real training and comparison

Training used the RTX 5070 Laptop GPU, PyTorch 2.13.0+cu132 and Ultralytics 8.4.170. It started from the existing YOLOv8n weights, froze the first 10 backbone layers, and trained a separate one-class vehicle candidate for 20 epochs with AdamW, learning rate 0.001, batch 8, seed 154 and input size 640. The original multi-class checkpoint was not overwritten. The new one-class candidate cannot replace the existing people/vehicle branch directly.

The best checkpoint was selected using masked development validation images. Its internal masked mAP50 was approximately 98%; that is **not** the original-image result, anomaly accuracy or a field result. This discrepancy is why we compare both models on original images at the same operating point.

| Original-image development validation (80 images, 416 boxes) | Existing detector | Fine-tuned candidate |
| --- | ---: | ---: |
| Precision | 68.4% | 55.0% |
| Recall | 96.9% | 98.6% |
| F1 | 80.2% | 70.6% |
| Matched vehicle boxes | 403 | 410 |
| Unmatched predictions outside exclusions | 186 | 336 |
| Missed labelled boxes | 13 | 6 |

The trial reduced misses but increased unmatched predictions, so it was **not adopted**. Differences in score calibration, category taxonomies and the masked training domain affect interpretation. The seven annotated occluded validation boxes are too few for a reliable occlusion-performance claim. This dataset cannot establish whether overlapping boxes represent a collision.

Numeric reports: `storage/detrac/baseline.json`, `candidate.json` and `comparison.json`. The retained checkpoint is `artifacts/models/detrac-pilot/20261012T173117Z/weights/best.pt`; its source/model/data hashes and exact training settings are in the run's `provenance.json`, and per-epoch metrics are in `results.csv`.

Six focused checks passed for XML clipping/truncation, track identities, entity rejection, duplicate matching, ignored-region overlap unions, retained-label masking and metric denominators. Actual preparation, GPU training and original-image evaluation all completed. The source/live model hash was checked before and after training.

## Rerun in VS Code

Open a PowerShell terminal in `road-surveillance`. The existing Python environment is used by the wrapper.

```powershell
# Reuse the downloaded subset and measure the original model.
.\scripts\run_detrac_pilot.ps1 -SkipDownload

# Prepare/download the bounded subset. Completed files are checked and reused.
.\scripts\run_detrac_pilot.ps1 -PrepareOnly

# Repeat a separate, versioned 20-epoch training trial and compare it.
.\scripts\run_detrac_pilot.ps1 -SkipDownload -Train -Epochs 20
```

No trained checkpoint is automatically installed in live monitoring. The next useful step is to add distinct recordings across rain/night/day, vehicle sizes and occlusion; validate the treatment of excluded areas; and choose any candidate confidence threshold using training/development data. Keep complete recordings grouped, and reserve original test recordings for a final comparison after model/threshold selection. Evaluate detection and tracking separately. Event-labelled clips are still needed for stalled/wrong-way/accident performance, and different human/crowd data is needed for the other anomaly classes.
