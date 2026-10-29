# Offline torso-scale fall comparison — October 14, 2026

Later frozen-setting check: [four additional sequences](additional-fall-check.md) catch one of two new falls and stay quiet on two normal reclining-on-bed controls with usable poses. One new fall remains missed. Those results are kept separate from the original four examples below, which motivated the rule change. The candidate remains offline.

The existing optional YOLO pose fall rule was evaluated on the same four previously consumed URFD sequences used for the final teammate-model check. Both the current target rate and every-third-frame rate were frozen before replay. All eight source replays completed: 1,200 decoded RGB frames and 269 inference observations. No new dataset, training or live camera was used.

## What failed in the existing rule

The existing rule produced no candidate on either fall at either rate. It also stayed quiet on both daily-activity/crouching controls. Missing poses and IDs remain visible rather than counting quiet output as reliable normal analysis.

At the faster rate, the original tracked person had reliable horizontal torso observations during each fall. The last upright anchor was refreshed while the body was leaning down, and the required hip drop was divided by the full person-box height. The measured drop remained below 0.35 box heights before the tracker lost the person. In the chair fall, legs contribute to a large person box even though torso movement is substantial. This is a concrete normalization limitation alongside pose/tracking losses.

## Offline candidate

`shared/experimental_fall_rules.py` implements a separate `TorsoFallRules` subclass. It reuses the existing quality, upright/horizontal angle, two-observation, missing-observation, gap-reset and camera-session track safeguards. After a usable upright observation, it replaces the box-height anchor scale with shoulder-midpoint-to-hip-midpoint Euclidean length measured in source pixels. Torso lengths below 12 pixels and nonfinite poses cannot establish an anchor.

The 0.35 ratio now means torso lengths rather than box heights. **This changes sensitivity; it is not the same physical threshold.** The experiment was motivated and checked using these examples. It does not modify the live `SceneRules`, camera sampling or the teammate's final CNN–LSTM weights.

| Sequence | Reference | Existing rule, current / faster | Torso experiment, current / faster | Faster experimental confirmation |
| --- | --- | --- | --- | --- |
| fall-01 | Publisher fall | None / none | None / candidate | 3.603s |
| fall-02 | Publisher fall | None / none | None / candidate | 2.202s |
| adl-01 | Publisher daily activity | None / none | None / none | — |
| adl-02 | Publisher daily activity | None / none | None / none | — |

At the current rate, too few consecutive qualifying observations occur before pose/track loss, so both falls remain missed. The faster experiment catches both falls and stays quiet on the two crouches. These are **reused development results**, not 100% general accuracy or independent validation. Source labels are whole-sequence categories; the candidate times are detector confirmation times, not manually verified RGB onset/latency measurements.

## Evidence and reproduction

`storage/teammate_evaluation/pose-fall-rule.json` caches only numeric observations: source clocks, session IDs, boxes, reliable keypoints, angles and anchor/run states. It records source/model/code fingerprints. Paired numeric replay first reproduces all eight original rule decisions; stale sources, models or rule code cause rejection. `storage/teammate_evaluation/pose-fall-comparison.json` fingerprints the baseline cache and experiment code. No scene pixels are saved as incident evidence, and no main incident, alarm sound, blockchain record or emergency request is created.

The dashboard section is under **Evaluation → Teammate falls and fights → Publisher-labelled falls → Pose-rule experiment — torso-scaled hip drop**. Its table shows both rates; the rate/sequence controls above choose the confirmation-run chart. The panel hides stale cache/model/code results.

The saved comparison is already available. Restart the dashboard to load changed files if needed:

```powershell
.\scripts\run_dashboard.ps1 -Restart
```

To reproduce inference and then compare:

```powershell
.\scripts\run_pose_fall_check.ps1
```

To compare the verified existing numeric cache without inference:

```powershell
.\scripts\run_pose_fall_check.ps1 -CachedOnly
```

Four new software tests cover seated-scale confirmation, crouches/already-horizontal starts, missing/gapped/different-person inputs, and collapsed/nonfinite torso rejection. Actual-data dashboard checks cover all eight rows, the two candidate times, quiet controls and stale-cache hiding.

The full regression suite passed **192 tests**. Two subsequent focused cache-integrity tests also passed, rejecting missing observations, changed source clocks/reference labels, incomplete decoded counts and inconsistent original candidate claims. Cached comparison verifies exact sampled frame numbers/timestamps before applying either rule. These software checks are separate from general fall-detection accuracy.

## Before any live change

Keep the candidate offline while adding distinct original recordings of falls and normal lying, bending, exercise, occlusion and crowded people. Freeze choices before independent validation. Verify faster sampling load and camera timing, rather than assuming a source-frame stride is the live rate. The final teammate branch remains separate; missing CNN–LSTM output does not veto other detectors. No risk percentage or road/street fall reliability is established here.
