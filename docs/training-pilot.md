# Offline training pilot — October 8, 2026

The highway and crowd rules are implemented. **No new anomaly model has been trained on WTS.** A separate frozen ResNet18 + LSTM trainer is now implemented, and its CNN forward computation and temporal-head optimizer passed a generated-input GPU software check on the RTX 5070. This check saved no candidate checkpoint and measured no detection accuracy.

Verification: 94 Python tests passed, including temporary generated-video training, masked unknown validation labels, independent test exclusion, invalid-cache rejection and source/split checks. Generated-video checkpoints were temporary and removed with the test workspace; only the official CNN backbone remains installed.

## Why training has not started

The teammate's Kaggle WTS mirror lists 810 videos, about 41.8 GB, but no annotations. The official caption link returned HTTP 401 during inspection. Request **video, caption and box annotations** through the [WTS authors' access form](https://docs.google.com/forms/u/1/d/e/1FAIpQLSe6eshgQQyf1wZmJkgnqsoDaFb_h-673qG7VHPxapkhh30_Gw/viewform?usp=send_form), linked by the [official repository](https://github.com/woven-visionai/wts-dataset#dataset-download). The user must provide/accept their own identity and terms. No form was submitted. Academic use and attribution/redistribution conditions are described on the [WTS homepage](https://woven-visionai.github.io/wts-dataset-homepage/).

WTS phase IDs describe stages of pedestrian/vehicle behavior, not our anomaly classes. Avoidance is not necessarily a crash. Captions must be reviewed and converted into explicit class labels and time windows; no automated keyword-to-accident labelling has been applied. Boxes alone are not accident truth. A normal-folder hint is not a reviewed negative. Manual video review can supply labels if annotations are unavailable, but requires inspecting every selected window and cannot manufacture positives.

## Prepared locally

- `data/training/pilot-plan.json`: eight overhead-view inputs, four official train and four official validation, about 569 MB total. These are review candidates, not verified positives/negatives. Different event trims and camera views sharing an original normal-recording timestamp are grouped together; the selected train/validation recording groups do not cross. Closely related recordings may still require a broader grouping audit.
- `data/training/manifest.json`: explicit unknown labels, unfilled reviewed start/end times and source hashes until files are registered. Initially selects the **accident** head only. No videos have been downloaded.
- `artifacts/models/training/resnet18-f37072fd.pth`: official ImageNet pretrained CNN, 46,830,571 bytes, full hash and URL in `docs/training-backbone-provenance.json`. These are visual-feature weights, not a traffic classifier.
- `storage/training/setup_check.json`: generated-input GPU check. `storage/training/readiness.json`: current data blockers. The dashboard's existing detectors and alert thresholds are unchanged.

## Pilot workflow

Open a project terminal in VS Code. The wrapper uses the existing Python environment; no extra installs are needed.

```powershell
# Checks readiness. Unknown labels and missing videos correctly block training.
.\scripts\run_training_pilot.ps1

# After obtaining/extracting the official data, use the directory containing videos/.
# Copies only the selected eight originals; existing differing files are not overwritten.
.\scripts\run_training_pilot.ps1 -VideosRoot 'D:\WTS'
```

Then review selected windows and edit the manifest. Use the same duration for every pilot window, for example 2.5 seconds with 16 distinct frames. For an accident window, `true` means an accident is visible somewhere within that window, `false` means reviewed absence throughout, and `null` means unknown. Do not transfer a whole-video positive to every temporal crop. Supply reviewer, label basis and known start/end seconds for every record. Additional windows need unique IDs but retain the original source group/path/hash. Official caption/box timestamps must match the chosen overhead view; vehicle-view timing can differ.

Training requires positives and negatives from **at least two original recordings each**, independently for both train and validation. This is a minimal pilot guard, not enough for a credible final performance estimate. A selection may fail to contain suitable positives: replace it with reviewed eligible scenarios and keep all views/trims grouped. Existing development evaluation clips are not silently reused for training. Confirm source/video overlap against the teammate's training data before calling any future test independent.

```powershell
# Only after readiness passes:
.\scripts\run_training_pilot.ps1 -Train -Epochs 20
```

## What the trainer does

It reads decoded frames into memory, samples 16 equally spaced frames over each explicitly reviewed window, keeps the whole image via aspect-fit black padding to 224×224, normalizes RGB with ImageNet mean/std, and extracts 512-dimensional frozen ResNet18 features. Full-frame padding deliberately differs from the stock ImageNet center crop to preserve road context; its usefulness must be measured. Four images per GPU batch bound CNN memory use. No decoded source frames or annotated source images are exported.

Features are cached under `storage/training/features`, with source-byte hash, window times, frame count, backbone hash and preprocessing in their identity. They may retain visual information: treat them as private derived data, not anonymous skeleton evidence. The pilot is limited to 1,000 windows, loads their numeric features into RAM and trains a 64-unit LSTM with per-class binary outputs. Unknown labels are masked, never treated as negatives. A maximum of 20 epochs by default and five-epoch validation-loss patience limit the initial run. Runtime depends on video durations/decoding, not just GPU speed; no completion-time promise is made.

Immutable run folders under `artifacts/models/training/runs` receive a candidate checkpoint, exact manifest snapshot and report containing provenance, per-epoch validation metrics, always-positive/always-negative baselines and selected epoch. Checkpoint selection uses validation loss, so validation accuracy is **not a held-out test result**. Test records are not used for optimization or scoring by this trainer. A later independent frozen evaluation must measure recall, false alerts and missed events, not just accuracy. Scores use a provisional 0.5 candidate cutoff and are uncalibrated. Existing live accident/fight cutoffs are unaffected; no automatic model replacement occurs.

## Coverage and remaining work

| Feature | Current approach | Training/data still needed |
| --- | --- | --- |
| Accident | Existing pretrained detector; offline CNN–LSTM pilot prepared | Reviewed collision windows and representative normal/overlap negatives, then independent evaluation |
| Fight | Existing pretrained detector + temporal classifier | Representative positive/negative fights; teammate model comparison |
| Fall | Experimental pose transition rule | Representative fall/non-fall videos and evaluation |
| Stalled vehicle | Fixed-camera tracked-position timer | Normal queues/parking negatives and genuine stalls; lane context and sufficient durations |
| Wrong-way | Tracked motion against configured lane direction | Both travel directions, camera/lane context; moving-camera footage is unsuitable for this rule |
| Crowd danger | Count, motion disagreement and growth index | Separate crowd data and defensible risk labels. Index percentage is not stampede probability |
| Restricted zone | Configured zone + tracked footpoint rule | Zone-specific testing; ordinary image labels cannot define camera-specific permission |
| Mugging | Manual suspected-mugging review label | Not automatically inferred from fights; additional evidence, labels and validation needed |

Only add supported supervised heads when their labels, duration assumptions and scene context are available. WTS alone does not supply a verified labelled set for all of these features. Real police/ambulance dispatch remains disconnected; alarm and local review/simulation workflows continue to use the existing confirmed candidates.
