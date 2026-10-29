# Paired accident detector check — October 14, 2026

Fresh inference compares the existing YOLO accident detector with the already-downloaded, pinned [DETR alternative](https://huggingface.co/hilmantm/detr-traffic-accident-detection/tree/38c6660dd2563da5eaf8ba62481b78ebec2fd5d6) across all **eight currently reviewed accident-labelled development videos**: five gallery accidents, one pedestrian clip and two normal traffic clips. The fight compilation has an unknown accident label and is excluded without inference. Existing reviews are retained; no further manual relabelling is needed for this comparison.

## Results and decision

| Detector | Accidents warned | Normal false warnings | Missed accidents | Clip accuracy | F1 |
| --- | --- | --- | --- | --- | --- |
| Existing live YOLO | 1 / 5 | 0 / 3 | 4 / 5 | 50% | 33.3% |
| Offline DETR alternative | 4 / 5 | 1 / 3 | 1 / 5 | 75% | 80% |

DETR recovers the head-on, sideswipe and single-vehicle clips missed by the existing detector, while preserving the T-bone candidate. It still misses the rear-end clip under the unchanged two-consecutive-sample rule. That clip's maximum score of **0.796** is insufficient to establish a candidate by itself.

The new normal-traffic check exposes a false warning on **`traffic-review-01` at source time 10.560s**, with maximum score 0.877. Walking and the other normal traffic clip stay quiet. The formal normal reference comes from the earlier whole-clip review; this score-only check does not establish the visual cause of the false warning or whether box overlap contributed.

The old six-clip DETR result of 83.3% did not contain these two normal vehicle clips. The expanded comparison's 75% remains a small **development** result, not independent accuracy or a 90% achievement. Predicting accident for every clip would already score **62.5%** because five of eight are positive. Training overlap and participant/source independence remain unknown. Recall improves, but the added normal false warning matters for an alert pipeline.

**The live YOLO detector is retained and DETR stays offline.** Both have important reliability limits; retaining the existing detector is not a claim that it is adequate for emergency dispatch. A future candidate decision needs more original normal/accident recordings, a frozen independent comparison and complete live-load checks. The final teammate human-anomaly checkpoint is separate and unchanged.

## Fairness and provenance

The selection, dependency hashes, exact frame grids and parameters were saved in a versioned `frozen-plan.json` **before** loading models for this run. Both detectors use the same 557 sampled frames, extracted from a complete decode of 4,168 original frames. All **557 existing-model scores reproduce exactly** from the active saved baseline, with maximum absolute difference zero, and all its decisions reproduce. Missing/duplicate/misaligned clocks or an incomplete decode fail the check.

No threshold is searched or changed: extracted detections use a 0.1 floor; candidates need score **≥0.6 in two consecutive observations no more than 0.7s apart**. A zero means no extracted accident region above the floor. Models' scores are uncalibrated and need not share a suitable operating point. First confirmation is source-relative threshold timing, not independently verified accident onset or real response latency.

YOLO uses its existing 640-pixel input. DETR uses BGR-to-RGB conversion, its pinned published processor with shortest side 800 / maximum longest side 1333 and ImageNet normalisation. The published class mapping has accident IDs 0 and 1, and vehicle ID 2; the maximum accident score is retained with separate per-ID scores. Every parameter loads without missing, unexpected or mismatched checkpoint keys. No generic backbone download occurs. Asset fingerprints, processor details and attribution remain documented in `accident-diagnostic.md`.

The GPU run took **94.803s including 5.276s model loading**, alternating both models offline. This is not concurrent-camera FPS or a latency benchmark. No source frames, incidents, physical sound, training, external messages or live-model replacement are produced. The active `storage/evaluation/latest.json` and prior six-clip comparison are preserved byte-for-byte; the new report has separate versioned paths.

## View and reproduce

Open **Evaluation → Accidents and fights → Accident detectors — fixed-policy development comparison**. Expand it to verify source/review/baseline/model/code/plan hashes. It displays clip counts, confusion metrics, confirmations and paired score traces, with optional playback of the existing source video. The normal false warning and rear-end miss are visible. The closed panel performs no dependency-hash reads, and changed inputs hide stale results.

Results are saved at `storage/evaluation/accident-recheck/latest.json`, with a versioned plan and report under that directory. The models, libraries and videos are already local. To repeat the comparison from the project PowerShell terminal:

```powershell
.\scripts\run_accident_recheck.ps1
```

Use the ordinary dashboard wrapper to view the results; the comparison does not replace the active detector or main incident queue. Software checks cover grid/label integrity, fixed confirmation and exact frame/score pairing. Actual-data dashboard checks cover all eight rows, the normal false warning, explicit rear-end miss, playback, default-tab integration, lazy loading and changed-source hiding. These checks are not new independent detection evidence.

The full Python regression suite passed **216 tests in 23.825 seconds**. The comparison panel and the actual default accident-evaluation tab also passed the saved-data, preview and stale-source checks.
