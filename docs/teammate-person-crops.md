# Teammate person-crop and real-input graph checks — October 13, 2026

## Completed experiment

An offline paired experiment compares the original full-image MoveNet inputs with enlarged tracked-person crops. Both branches receive exactly the same object detections, ByteTrack IDs and timestamps, with the same every-third-source-frame sampling schedule, per-person 30-pose history, confidence/body-joint gates, 0.8 score threshold, 0.1 class margin and two-window confirmation. Cropping is an input experiment; no live setting, model weight or alert threshold is replaced.

The inputs are the complete reviewed walking clip (433 frames, 145 sampled observations at 8.333 FPS) and frames 6,165–6,479 of the fight compilation, covering the previously inspected restaurant scene at 205.5–216.0s (315 frames, 105 observations at 10 FPS). Only **748 source frames** are decoded; each sampled frame serves both branches. These are two previously consumed development sources. Interval selection follows earlier inspection, and the restaurant tracker/histories start fresh, so its counts cannot be compared directly with the full-compilation cadence report's 249 windows.

| Input | Accepted person observations, full → crop | Scored person windows, full → crop | Highest fighting score, full → crop | Confirmed fight/fall alerts |
|---|---:|---:|---:|---|
| Walking, full reviewed clip | 118 → 646 | 0 → 50 | unavailable → 0.454278 | None |
| Restaurant diagnostic interval | 202 → 220 | 80 → 98 | 0.460853 → 0.458864 | None |

The walking history grows from a maximum of 23 poses to the required 30, allowing the checkpoint to score it for the first time. However, **fighting is the highest class in all 50 scored walking windows**, despite the existing no-fight review. Fighting is also the highest class in all 80 full-image and 98 crop restaurant windows. The scores remain below 0.8, so no candidate is generated. This distinguishes a quiet alert policy from correct normal/fight classification. It is a warning against lowering the gate on the fight demo alone, not a new overall accuracy estimate.

All fall references remain unknown. The restaurant interval inherits no automatic positive label from the parent compilation: it lacks formal actor/event labels. Prior spot checks visibly show a confrontation involving chairs, but scored actors and every event instant are not adjudicated. Overlapping windows and repeated person observations are not independent examples. Estimated pose confidence is not independently measured joint accuracy.

## Geometry, identity and limits

For each sampled frame, up to six tracked people are selected by detection score, with a stable ID tie-break. A source-pixel square includes 20% context per side, clipped to the frame. Targets narrower than 12 pixels or shorter than 32 pixels remain unavailable. MoveNet processes each crop locally. Its crop padding is undone; keypoints and boxes are restored to source pixels and then the original full-image padded square. The existing matcher checks all tracked person boxes and accepts only the crop target's unambiguous ID. The original hip-centred/shoulder-width normalization follows projection. Changing crop size therefore does not itself become apparent body movement; confidence values are preserved.

An extra crop-specific guard rejects both IDs if at least eight shared reliable body joints have a mean source-square distance at most 0.02. This avoids nearly identical estimates being assigned to two IDs. It may also reject distinct close people and does not prove identity continuity. The restaurant run rejects four such ID observations. No missing pose is invented or bridged.

The walking scene is crowded: its 1,853 tracked-person observations exceed the six-crop budget, resulting in 983 skipped target opportunities. Crop raw-pose counts include other people appearing in overlapping crops; **646**, rather than the larger raw proposal count, is the accepted unique-target observation total. Neither branch has complete per-person coverage. Full-image MoveNet itself has six output slots; low-score slots are often empty. No all-people recall or dense-crowd accuracy is claimed.

PyTorch CPU work is limited to two threads in this offline process; the isolated OpenVINO/MoveNet worker has its own configuration. Only the object/human branches run here, not the separate accident and legacy fight detectors. The paired work's timing is not a live multi-model benchmark. No camera, browser sound, external dispatch or production incident write is invoked.

## Original graph and normalization agreement

Numeric outputs, tracked coordinates and crop rectangles are stored in a versioned, fingerprinted gzip cache (about 4.4 MB). No original/crop RGB pixels or source-frame recording is saved. This enables reproducible checks without repeating video inference.

The first and last scored person windows from each available interval/input branch supply **six real pose cases**. Replaying the numeric cache reproduces all saved scoring-window counts. The checked original NumPy training normalization function is extracted and executed without importing the training module or running its top-level setup. The original TensorFlow.js graph independently loads the pinned model topology/weights and normalizes the raw cases with the browser operation. Python scores match within the fixed 1e-6 CPU tolerance; top classes match. The largest observed score difference is **5.96e-8**. Training normalization is identical on these cases, and the largest browser-normalization difference is **1.91e-6**, within the 2e-5 absolute plus 1e-6 relative tolerance.

This finds no adapter/normalization mismatch in the selected real windows. It does not verify the checkpoint's actual training data, settings, test split, performance report or reported 80%. The source browser also filters its pose history with stride two and maps only the `fall` winning class into its returned anomaly label; its displayed behaviour is not a benchmark for RoadWatch's separate fight routing. No upstream browser code is modified.

**Decision: keep crops offline.** Before treating this checkpoint as a reliable normal/fight/fall classifier, obtain its actual exported checkpoint/test report and source-separated labels, then investigate why normal walking and the restaurant inputs receive similar fighting scores. Use clear actor-labelled fall/fight/normal footage and separate development/test recordings. Preserve the existing standalone fight detector while this optional branch is evaluated.

## Reproduce and view

```powershell
.\scripts\run_teammate_crop_check.ps1
```

The wrapper runs the bounded crop experiment followed by the real-input original-graph check. Results are saved separately as `storage/teammate_evaluation/crop-comparison.json` and `real-pose-parity.json`, with versioned numeric caches and report copies under `crop-runs`. Earlier full-video/cadence reports, reviews and model files are preserved. No download or training is required.

Restart the dashboard, then open **Evaluation → Teammate falls and fights → Offline person crops — pose quality comparison**. It displays paired coverage, accepted observations, top-class counts, class values, pose histories, the walking-control warning and the original-model agreement. Review/model/code/source/cache fingerprint changes hide stale results.

All **178 Python tests passed** at this stage, including seven new geometry, identity, complete-interval decoding, cached-history and normalization checks. Actual-data AppTest verified the four paired rows, walking-control warning, six real-window agreement and 178 combined restaurant windows. A simulated numeric-cache fingerprint change hid stale results without modifying files. The owner subsequently confirmed this is the final checkpoint behind the reported 80%; [the final-model comparison](final-model-and-fight-branches.md) retains it alongside the existing independent detector.
