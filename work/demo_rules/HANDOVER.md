# Claude wiring handover — 22 October 2026

Scope: opt-in development demonstrations only. No existing model, threshold, alarm policy, database or frozen-test score changed. Dashboard/shared ownership stays with Claude. Full source backup: `backups/codex-demo-rules-20261022T044940Z/`. Protected baseline: `backups/codex-dashboard-20261021T160918Z/protected-before.json` (220 files).

## What to wire

```python
from edge.rules_status import demo_rule_status
from edge.rules_runner import run_case, playback_alerts

# Separate readiness table; includes the two failures and all limitations.
rows = demo_rule_status()

# Load once per selection, not on every UI frame. No inference in this call.
result = run_case("fall-incident")
video_path = result["playback_file"]
samples = result["samples"]

# Call with actual video player time, not wall time. Stable IDs allow latching.
alerts = playback_alerts("fall-incident", player_seconds)
```

Manifest: `DEMO_VIDEOS/RULES_DEMOS.json`, eight files/four pairs, plus six status rows. Do not append these to or overwrite the protected original `DEMO_VIDEOS/verification.json`. `read_case()` checks source/trace/code hashes, source-to-trace binding, alarm times against actual recorded alarm rows, and incident/normal qualification. Tampered/missing inputs must show unavailable, never silently become quiet.

`samples` use player `seconds`. Fight rows contain `score`, fixed `threshold=0.50`, `alarm`, `kind`, `status`. Rule rows contain `index` (0–100 or `None`), `alarm`, `reason`, `status` and diagnostics. Plot the actual numeric history only up to current player time. Preserve `None` gaps. Keep fight score and rule index labels/scales distinct. Never label an index or score as accuracy or incident probability.

`playback_alerts()` returns **all previously reached recorded alarms**, each with stable `id`, `kind`, `seconds`, `label`, `status`, `recorded_demo=True`. It derives them from a hash-verified detector trace. Adapt these to the dashboard's existing latched sound mechanism; an alarm stays on until silenced. Deduplicate by ID for the current playback session. Mark the mode **recorded demo**, not live inference. Create a new playback/session ID and clear its emitted-ID set when switching clips or explicitly restarting; do not let old scene alarms leak into the next clip. Repeated callback polling must not immediately re-arm a silenced event. Neither helper plays audio or creates database events itself.

The original saved-video Demo mode was passive. This task has **not** wired sound/chart panels or changed their behaviour; Claude owns those edits. Do not assume the old ONNX fight path now uses this candidate.

## Qualifying pairs and limits

| Kind | First alarm in incident | Normal | Extra development controls |
|---|---:|---|---|
| Own fight | 12.5 s | Quiet | Accident-normal, mugging-normal quiet |
| Virtual zone | 29.8 s | Quiet | Mugging-normal quiet; TUD crossing alarms as people enter same virtual polygon |
| Pose fall | 17.2 s | Quiet | Fight-normal, TUD crossing quiet |
| Dense crowd-motion proxy | 11.6 s, 36.0 s | MOT17-04 full35s quiet | Original12s MOT17-08 control quiet; full-sequence follow-up alarms14.6/15.4s |
| Stopped vehicle | **Missed** | Quiet | Accident-normal quiet; wrong-way-normal alarms at 8.0 s |
| Weak mugging | **Missed** | Quiet | Fight-normal, TUD crossing quiet |

No stopped/mugging pairs copied into the new pack. Implementations remain disabled unless explicitly enabled; do not list these as ready. Camera movement, tiny people/vehicles, fragmentation, perspective and occlusion remain limitations. Zone means only membership of the declared polygon, not actual unauthorised access. Crowd is an image occupancy/motion proxy, not stampede probability. Mugging cannot establish theft or intent. Pose rules use the object track ID and associated reliable keypoints; no ID stitching.

All new rules require the exact label **"rule-based, demo-tuned, not measured"**. The trained fight candidate is labelled **"trained video model, demo replay; not remeasured"**. Do not replace existing measured P/R/F1/counts with these demo outcomes. The initial pair and one documented revision were used for development; two predeclared extra clips per method were checked separately. No frozen-test clips were scored. Several demo intervals share recordings; they are not independent accuracy samples.

## Optional fresh inference and live numeric integration

`run_case(case_id, recompute=True)` explicitly recomputes the chosen demo only. CLI: `python -m edge.rules_runner --case fall-incident --recompute`. Default is saved replay. Do not call recompute in a Streamlit render loop; use an explicit worker action.

For opt-in future live wiring, the pure `DemoRules(enabled=[...])` in `edge/rules_demo.py` takes `update(seconds, objects, size, camera_motion)` and returns rows. `objects`: list of `track_id`, `class_name`, normalised `[x1,y1,x2,y2]` `box`, optional 17 `[x,y,confidence]` `keypoints`. `size` is `(width,height)` in source pixels; strictly increasing source time. Use a new engine per camera/session. Missing tracks and gaps reset dwell; camera motion >0.06 image units/s suppresses rules. Rules default to **none enabled**. A row's `alarm` boolean, not `index==100`, is the candidate event.

`DemoObservations` in `edge/rules_extract.py` is an offline adapter, not a replacement camera worker. It uses unchanged object/pose weights, `conf=0.10`, numeric SceneTracker output, 5 fps, full-frame 640px (zone/crowd), 1280px+pose (fall). Stopped's failed probe used 1280px ROI `[.25,.18,.95,.75]`. Mugging's failed probe used 1280px. Global motion uses median Farneback flow. Cached source SHA and settings identify every numeric observation file. Original source images are never saved by inference; explicit review sheets are only under this task's work folder.

`FightDemoScorer.update(bgr_frame, source_seconds)` consumes **every decoded frame**, buffers a causal 2s window, then scores every 0.5s using 16 sampled frames, RGB171x128, centre112 crop, Kinetics mean/std. It requires two consecutive scores >=0.50, no early window padding. It loads only run `artifacts/models/training/video_runs/20261020T090129666898Z/candidate.pt`, verifies report SHA/classes/threshold. This is separate from the older ONNX live model; no threshold was lowered.

## Verification and provenance

- `final-status.json`: all six outcomes and extra controls.
- `pack_traces/`: source-bound numeric timelines.
- `pack_verification/summary.json`: fresh replay of all eight copied files; every alarm time must match. `pack-verification.log` records execution.
- `qualifying-event-review.jpg`: source frames with detections at actual zone/fall/crowd trigger times; visual check confirms visible people, staged fall, group movement. Not labels for training.
- `initial-reports/`, original summaries and `revision2-summary.json`: failed attempts and bounded revision retained.
- `full-suite.log` and `completion.json`: final software tests and protected-file check. The 220 protected files must remain unchanged. Models/tests/evaluation metrics were not rescored.

No downloads, training, emergency calls or Claude-owned source edits were performed by this task.

Final result: **298 software tests PASS** (24.638 s), including 16 new rule/replay tests. TEMP/TMP were set only in the test subprocess to the canonical project-local `work/demo_rules/test-temp/`, avoiding the known Windows short-path fixture issue. **220/220 protected fingerprints match**, zero missing; all pre-existing backed-up edge/test/demo files also match except the explicitly authorised README edit. **8/8 packaged-file replays match** the recorded alarm times. No original verification record was overwritten. `completion.json` contains hashes and counts. No own inference/test helper remains running after completion.

## Later22 October: dense crowd replacement and street-weapon search

This entry supersedes the first pack's4.2s crowd timing/source. **Reload `RULES_DEMOS.json` and clear any cached old crowd selection/timeline.** The case IDs and filenames stay `crowd_risk-incident` / `normal`, but video/trace SHAs and durations changed. Do not reuse an old cached4.2s alert. The new pair is byte-identical full **MOT20-04** dense square83.2s (alarms11.6/36.0s), and **MOT17-04**35s street (quiet). No rule, threshold, inference resolution, clock rate or video speed changed. Source pages declare CC BY-NC-SA3.0; see README attribution.

Fresh inference on both exact copied files reproduced these times; `clip_refresh/fresh-crowd-verification.json`. Previous crowd assets/manifest/README are under `clip_refresh/before/`; previous traces remain untouched. The first `pack_verification/summary.json` and `completion.json` are historical. Current follow-up verification lives under `clip_refresh/` and includes current pack fingerprints. Six other case videos/traces are unchanged.

The denser MOT scene is **ordinary unlabelled crowd activity**, not verified panic or a stampede-positive recording. Present it as a **crowd-motion rule candidate**, never an actual stampede or risk probability. Search results over14 existing sequences show additional candidate alarms on ordinary pedestrian recordings; complete results are logged, no accuracy claim. Normal similarity to non-frozen MOT17-03 is a same-camera hint, not new independent evidence.

No street handgun replacement accepted. `clip_refresh/WEAPON_STREET_SEARCH.md` documents sources, licence checks and the one withheld review download (original WebM remains only in work). No weapon inference or alarm claim was added. Original protected shop example is unchanged. Dashboard/shared remain untouched; Claude owns wiring. All new work stays in work/demo_rules/ and allowed DEMO_VIDEOS files plus the required worklog.
