# Vehicle overlap and occlusion check — October 13, 2026

## Decision

**Retain the default live tracker.** The experimental box-overlap association improves matched-observation recall, but produces more unmatched outputs and identity regressions in some difficult recordings. It remains an offline candidate; improving one suspected-breakdown car is insufficient for adoption.

This comparison reuses **320 cached tracking observations from eight already-consumed UA-DETRAC recordings**, with 3,779 retained annotated vehicle boxes. These recordings were originally part of the dataset test split, but they were already evaluated earlier in RoadWatch. This reuse is therefore **development evidence**, not a fresh held-out test. No new downloads, training or original-recording consumption occurred; the 32 remaining original test recordings were not accessed. The earlier frozen model-comparison report/protocol were preserved.

## Comparison and results

The same original YOLOv8n detections feed both tracker branches. Detector confidence floor 0.1, NMS IoU 0.7, input 640, class-separated states, activation 0.25, matching threshold 0.8 and buffer 6 remain unchanged. The only changed parameter is detection-score fusion, enabled for the default and disabled for the experiment. A separate versioned protocol records the choice, matching criteria and source/model/code hashes before this comparison's inference; these previously seen sources are explicitly identified.

Original XML annotations, image fingerprints, dimensions, retained boxes and exclusion regions are checked. Ground-truth matching is one-to-one at IoU ≥0.5. A ground-truth vehicle enters the overlap subset when its box overlaps another retained vehicle at IoU ≥0.1; occlusion uses the XML annotation flag. These subsets may overlap. The default counts exactly reproduce the earlier consumed-sample tracking result.

| Tracking observation diagnostic | Default tracker | Overlap association, offline |
|---|---:|---:|
| Matched / unmatched / missed boxes | 2,376 / 268 / 1,403 | 2,578 / 400 / 1,201 |
| Precision | 89.9% | 86.6% |
| Recall | 62.9% | 68.2% |
| F1 | 74.0% | 76.3% |
| Annotated occluded-box recall, 1,527 observations | 82.7% | 83.9% |
| Overlapping-box recall, 2,006 observations | 67.0% | 69.1% |
| Adjacent matched-ID changes, each branch's own pairs | 27 / 2,247 | 26 / 2,419 |
| Visible missed-observation returns | 19 | 29 |

The experiment retains 202 additional target observations but adds 132 unmatched tracking boxes. Those unmatched boxes are **not incident alarms**, and the table does not measure accident, wrong-way, stationary, fight or crowd accuracy.

An additional paired check conditions on the same ground-truth vehicle being matched by **both** trackers at both adjacent observations. On 2,222 such pairs, ID changes are 27 for the default versus 19 for the experiment. On the 1,650 common pairs affected by box overlap or annotated occlusion, changes are 20 versus 17. Missing observations are excluded from these comparisons, so these conditional counts must be read alongside recall; they are not overall tracking accuracy, official IDF1 or MOTA.

The pooled improvement does not hold uniformly. Rainy `MVI_40863` has slightly lower experimental recall, 99 versus 64 unmatched outputs, and two difficult common-pair ID changes versus zero. Night `MVI_40742` has four difficult-pair changes versus three and 16 unmatched outputs versus seven. The other rainy recording improves difficult-pair ID changes from 17 to 11, but unmatched outputs rise from 84 to 128. These regressions satisfy the predeclared reason to keep the hypothesis offline rather than install it based on pooled gains.

## Collision interpretation and remaining work

Two overlapping boxes remain two independently scored objects when their detections support distinct assignments. A single predicted box cannot count as matching both vehicles. Box overlap may result from camera perspective, partial occlusion or nearby travel; it does not establish a physical collision and is not an accident trigger. RoadWatch's accident model remains separate and needs event-labelled evaluation.

This comparison uses short blocks sampled every eight source frames at nominal 25 FPS. It does not establish long-video identity continuity, live latency, multi-camera operation or behavior during all crossings. Vehicle-only source labels also do not validate the people/pose branches. Further development should balance weak-object retention with unwanted outputs and validate crossing/occlusion recovery before freezing a candidate for genuinely unseen source recordings. A real continuously stationary positive is still needed for the ten-second stop rule.

## Review and reproduce

Restart the dashboard. In **Evaluation → Highway and crowd → Broken-down vehicle - moving example**, expand **Overlap and occlusion checks — cached development sample**. The pooled metrics, paired counts, per-recording regressions and explicit decision are shown alongside the earlier one-car experiment. Fingerprint changes hide stale results.

```powershell
.\scripts\run_tracker_overlap_check.ps1
```

This command uses only cached inputs and the verified existing GPU Python environment. It saves a versioned protocol/report and `storage/tracker_overlap_check/latest.json`. It never changes live settings, model files, the production incident database or the original reserved-comparison artifacts, and does not play sound or send requests.

All **164 Python tests passed**, including overlapping-object one-to-one scoring, paired identity swaps, missing-match exclusion, sampling gaps and duplicate identity rejection. Actual-data Streamlit AppTest verified the comparison panel, regression decision and collision/metric scope. The original source-policy/report/manifest fingerprints and current live model/report remained unchanged.
