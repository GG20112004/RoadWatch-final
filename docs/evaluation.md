# Detection evaluation

The walking clip and two additional traffic samples are now reviewed as accident/fight negatives. The upstream demo is reviewed as fight-positive; its accident label remains unknown. Whole-video evaluation accepts inputs up to five minutes. The earlier preparation instructions remain in [next-evaluation.md](next-evaluation.md).

## Latest reviewed baseline — October 8, 2026

All nine development videos completed, with 1,432 sampled frames in 95.1s including model load. Source/manifest/model fingerprints were verified after the run. No model training or threshold changes occurred.

| Detector | Known-label clips | TP | FP | TN | FN | Clip accuracy | Recall |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Accident | 8 | 1 | 0 | 3 | 4 | 50% | 20% |
| Fight | 4 | 1 | 0 | 3 | 0 | 100% on these four clips | 100% on one positive |

The positive fight example is the upstream author's demo, not an independent test video. One positive and three negatives are too few to claim general fight accuracy. Five gallery fight labels and the demo's accident label remain unknown and are excluded. The accident model also flagged the fight demo (maximum score 0.646); without an accident label, this is not counted as a false positive or correct detection. The fight maximum there was 0.916, an uncalibrated model score rather than accuracy. No held-out test set is present. The highway/crowd rules require separate evaluation.

The current report is `storage/evaluation/latest.json`; a retained copy is `storage/evaluation/reviewed-baseline-2026-10-08.json`. The production incident database was not modified, no decoded source images were saved, and notifications remained disabled. Next: compare the teammate's model on the same reviewed clips, collect additional independent positives/negatives, and evaluate the tracking rules on suitable fixed-camera footage. Older results below describe earlier dataset states and are not the current metrics.

The Evaluation tab and run_evaluation.ps1 now measure whole-video candidate presence using the existing pretrained models. This helps identify missed incidents and false positives before changing models or considering an LSTM experiment. It is separate from the saved inference smoke tests, source-relative incident grouping and live camera score charts.

## Prepared clips

Five public real CCTV examples were downloaded from the [ACCIDENT authors' gallery](https://accidentbench.github.io/): head-on, rear-end, sideswipe, single-vehicle and T-bone examples. They were selected by category before running our detector. The five videos total 9,752,939 bytes; their hashes and sizes match the pinned Git LFS pointers. Download sources and the repository commit are recorded in evaluation-data-provenance.json. This curated gallery is not the full benchmark or a representative independent test set. Its accident labels come from the publisher's whole-video gallery categories, not our model's predictions. Fight labels remain unknown.

The earlier user-downloaded 17-second walking clip is also copied into data/evaluation. Both of its labels initially remain unknown. Review it rather than assuming a filename establishes ground truth. It is a pedestrian scene; additional normal vehicle traffic is needed for meaningful road surveillance evaluation.

All six starter clips are assigned to development. We do not know the pretrained models' full training data, so overlap with the public examples cannot be ruled out. No held-out accuracy claim is made. The [publisher's Kaggle listing](https://www.kaggle.com/datasets/picekl/accident) identifies the dataset license as CC BY-NC-SA 4.0; no separate license file for the website's gallery was identified. Retain attribution and check applicable asset terms before redistribution. Downloaded video files are excluded from Git.

## Review the walking clip in VS Code and the dashboard

Start or restart the dashboard with .\scripts\run_dashboard.ps1. Stop camera monitoring before the offline model run.

1. Open Evaluation and select Walking clip — needs review.
2. Tick Show original evaluation video for label review and watch the whole video. This plays an existing offline input; it does not activate a camera or save decoded source frames.
3. Choose an accident label and a fight label independently: Unknown / not reviewed, No incident in this video, or Incident occurs in this video. Use unknown if the footage is ambiguous. A general fight label does not establish road-rage motive.
4. Enter your reviewer name, confirm whole-video review and save. Names are self-reported. Changing labels hides old metrics until evaluation is run again.
5. In a separate terminal at the road-surveillance root, run:

```powershell
.\scripts\run_evaluation.ps1
```

Refresh the dashboard to read the updated report. The blockchain node is not needed for this step. The evaluation does not modify the production incident database, submit requests or write source-frame images. It saves numeric predictions and measurements to storage/evaluation/latest.json.

If preparing a new copy of the project, run .\scripts\run_evaluation.ps1 -PrepareOnly first. The data preparer preserves existing labels and refuses to overwrite a changed downloaded file. It downloads the small gallery subset, not the full multi-gigabyte dataset.

## What is measured

Each video starts with a fresh temporal feature window. Both models run through LiveModels with the established preprocessing. Offline sampling targets approximately 3.2 frames per source second; integer frame-stride rounding makes the exact rate vary with source FPS. This uses video timestamps, not real camera scheduling.

The accident threshold remains >= 0.6; fight remains > 0.8. A candidate requires two consecutive scored samples, with gaps no greater than 0.7 seconds, matching the live confirmation policy. A video prediction means at least one such candidate occurred anywhere in that video. This does not measure correct collision timing, box localization, person identity or per-camera field performance.

The report includes separate accident/fight confusion counts: true positives, false positives, true negatives and false negatives. Recall measures how many labelled positive clips were flagged. Specificity measures how many labelled negative clips were unflagged. Accuracy, precision and F1 are withheld when scored positive or negative examples are absent; this avoids a misleading percentage from a one-class starter set. Undefined ratios remain null rather than becoming zero or perfect scores.

Unknown labels, insufficient adjacent scores and decode/inference failures are excluded explicitly, with counts. A failed video cannot become a correct negative. The dashboard hides metrics after labels, source bytes or model files change. Hashes include the external ONNX classifier data file. Recorded throughput is offline sampled inference throughput, not live capture FPS or emergency response latency.

Keep all excerpts or copies of an original video in one dataset split. Manifest validation blocks matching source groups and exact file hashes from crossing development/test/train splits. Similar re-encodings and unknown pretrained training data require separate review. For future training, use development for tuning, freeze model/threshold choices, then evaluate a distinct test set. Do not choose clips or labels to raise the score.

## First result — October 3, 2026

All six videos decoded and ran through both actual models. The accident pipeline flagged one of five publisher-labelled accident examples (20% recall on this tiny development subset), with four missed positives. The walking clip was unflagged, but it remains excluded from metrics until labelled. Accuracy, precision and F1 are currently unavailable because there are no reviewed negative labels. All fight labels are unknown, so no fight accuracy measurement exists.

Of the four missed accident videos, three produced no accident detections above the detector's 0.1 extraction floor; the remaining one peaked at 0.373, below the unchanged 0.6 threshold. Thus, these misses were not merely single spikes rejected by the two-sample rule. Model generalization needs improvement. The result does not establish an overall deployment recall rate or meet a 90% accuracy target.

The run processed 347 sampled frames from about 105 seconds of source video in 25.2 seconds including model loading on this laptop. It was not paced as a live stream. All 56 Python tests passed; the suite checks live/evaluation policy consistency, unknown handling, confusion calculations, leakage guards, failed-read exclusion, review confirmation and stale-report handling.

## After the walking review and accident diagnosis

The user reviewed walking-review as no accident and no fight. The rerun has six scored accident clips: TP 1, FP 0, TN 1, FN 4, giving 33.3% preliminary development accuracy and 20% recall. The reviewed walking clip contributes the single negative. Fight has one scored negative and no scored positives, so its accuracy remains unavailable. The test split remains empty.

Increasing accident input size from 640 to 1280 on the exact same saved sample positions did not recover another accident clip. The diagnostic reproduced the original baseline before testing that change. See [accident-diagnostic.md](accident-diagnostic.md) for the six-video comparison, the isolated published DETR candidate experiment and commands. Candidate results are kept separate from the active model report and live pipeline.

The isolated DETR candidate subsequently found four of the five accident clips, with no alert on the walking clip: TP 4, FP 0, TN 1, FN 1, 80% recall and 83.3% development accuracy. This is promising for further testing, not a deployment claim: always predicting accident would also achieve 83.3% accuracy on this imbalanced set. More normal vehicle traffic, independent accident clips and known fight positives are needed. The live model remains unchanged.
