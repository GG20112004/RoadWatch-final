# Claude work log — RoadWatch

Claude updates this file after every action that reads, changes or decides
something in this folder. Newest entries are at the bottom. Times are IST
(Asia/Calcutta). If Claude runs out of usage, send this file plus
`CLAUDE_HANDOFF.md` (section 11) to Codex.

Legend: READ = read-only inspection · WRITE = file changed · DECISION = plan
agreed with Gowri · OPEN = waiting on someone

---

## 2026-10-18

**12:57 READ** — Read `CLAUDE_HANDOFF.md` (16 Oct) and `README.md`. Listed the
project tree. The only file newer than the handoff is `docs/project-status.md`.
No `storage/integration/road-video-check/` results exist.

**13:00 READ** — Inspected `edge/road_video_check.py`, `edge/video_zone_check.py`,
`edge/anomaly_video_check.py`, `edge/live_zone_check.py`,
`dashboard/road_video_panel.py`, `dashboard/street_video_panel.py`,
`dashboard/app.py`, `shared/street_video_library.py`,
`tests/test_street_video_library.py`, `data/road_demo/manifest.json`,
`data/evaluation/traffic_rules_manifest.json`, `data/training/road-fight-trial.json`.
Findings:
- BUG: `road_results()` in `dashboard/road_video_panel.py` raises `KeyError`
  when a run has started but no sample exists yet (empty `rows` →
  `pd.DataFrame([])[[...]]`). Reproduced with pandas. Not fixed.
- Stale assertion "previews reference footage" in `tests/test_street_video_library.py`.
- No `tests/test_road_video_check.py`.
- OTA wrong-way clock mapping verified statically (564 viewing frames @30fps ↔
  188 original @10fps, 188 sidecar timestamps). Runtime equality with 15.728s
  confirmation still unverified.
- Fight trial: 3 windows still "needs explicit frame review".

**13:05–13:19 DECISION (proposed, awaiting Codex/Gowri confirmation)** —
Datasets: Fight = RWF-2000 (official, street-filtered) + Surveillance Camera
Fight Dataset + UCF-Crime/UCA street clips. Accident = CADP + TAD (deduplicated),
TAR excluded (reuses UCF/Accident-Bench). AI City 2019–21 dropped (no reply to
access request > 1 week). Frozen ~20% source-grouped test split before training.
Excluded from final tests: Fighting027, Robbery032, 10 trial sources, 5 ACCIDENT
clips. 90% target = per-anomaly on a frozen held-out road test set, not
project-wide.

**13:14 WRITE** — Appended section 11 (session log, findings, stampede status,
dataset table, 90% approach, next-agent checklist) to `CLAUDE_HANDOFF.md`.
No code changed.

**13:20 OPEN** — Gowri is sending Codex a question list (existing models'
training data, full list of used sources, 90% scope/metric, dataset plan,
AI City, pre-fight reviews, pipeline changes since handoff, working agreement).
**Instruction from Gowri: no coding or downloading until confirmed.**

**13:23 WRITE** — Created this `CLAUDE_WORKLOG.md`.

**13:24 READ** — Codex's answers (relayed by Gowri; Codex also appended a note
to handoff section 11). Key facts:
- Existing fight ONNX: upstream says trained on data derived from **RWF-2000**.
- Teammate HADS: README says trained on **RLVS + SCFD** + unnamed fall set;
  no split/test files found.
- Udith accident.pt: "custom dataset", overlap with CADP/TAD unknown.
- Extra consumed sources: Udith rear_collision_10 (smoke test), upstream fight
  demo.mp4, Roboflow vehicles.mp4/vehicles-2.mp4, Burglary084 (viewed, rejected),
  30 UCA candidate IDs in `work/selected-road-ucf.txt` (descriptions only).
- AI City request Codex can trace was WTS/2024 Track 2, not 2019–21.
- No 90% rubric/metric known. Pre-fight windows unreviewed. Crash confirmed, unfixed.

**13:25 DECISION (proposed, revised)** — Use RWF-2000/SCFD for **training and
validation of the new model only**. Final fight test set must contain **no
RWF, SCFD or RLVS** footage: use unused UCF-Crime street fights (the 30 IDs in
`work/selected-road-ucf.txt` were only read as text, videos unseen, so usable)
+ NTU CCTV-Fights if access granted. Accident: CADP+TAD held-out split;
existing accident.pt results on it labelled "overlap unknown". OPEN: Gowri to
define 90% scope/metric.

**13:29 DECISION** — Gowri's targets: all anomalies, precision/recall/F1 ≥90%
(80% floor), context-aware (fewer false alarms). Claude advised stampede and
mugging can't be honestly measured without labelled data → experimental.

**13:30 DECISION** — Gowri authorises downloading any relevant datasets; has no
own footage; disk space is not a concern. Claude's cloud workspace cannot reach
HF/Zenodo/Kaggle (proxy refused), so downloads must run on the laptop (Codex or
Claude via computer use).

**13:31 WRITE** — Created `DATASET_PLAN.md` (targets, exclusions, exposure rules,
prioritised dataset list, execution order). No downloads yet.

**13:41 OPEN** — Gowri asked Codex to run the downloads from `DATASET_PLAN.md`.
Claude paused: no edits to project files (other than this log) while Codex works.
On return: read Codex's receipts in `data/external/*/` and its section-11 note,
then verify exclusions/dedup before any split.

## 2026-10-19

**09:41 READ** — `DATASET_DOWNLOAD_STATUS.md`, `batch-status.json`, helper logs,
`data/external/` listing, SCFD receipt. Codex's runner (PID 51376) still active;
Claude did not touch downloads.
- SCFD: complete. 303 receipt entries; all sizes on disk match receipt; no partials.
  Only usable dataset so far (train/val only).
- CADP: annotations only — footage link 404. **Accident plan now depends on TAD.**
- TAD: ~3.5 GB of .part chunks; job failed on `Range transfer deadline` (35 s per
  range, too strict for slow host). Needs resume with a longer deadline after
  runner stops.
- UCF-Crime: ~22 of 85 originals finished (0.36 GB), still downloading; slow.
- Falls, OTA, UCSD: failed 04:10 IST-ish with `getaddrinfo failed` (DNS / internet
  dropped, likely laptop sleep or Wi-Fi); UCSD restarted and resuming.
- Nothing extracted, deduplicated or split yet.

**09:45 DECISION** — Gowri: write Codex resume instructions; start training while
downloads continue. Instructions given in chat (fix TAD 35 s range deadline →
~300 s, resume from existing chunks; resume falls/OTA; keep laptop awake; don't
touch Claude-owned training paths).

**09:47 WRITE** — Added `work/scfd_pilot/build_scfd_manifest.py`,
`run_scfd_pilot.ps1`, `START_SCFD_PILOT.bat`. Builder verifies every SCFD clip
against `data/external/scfd/receipt.json` (size + SHA-256), drops byte-identical
duplicates, groups consecutive clips with same fps/resolution as one presumed
source recording, splits ~80/20 by group (seed 154), copies verified clips to
`data/training/videos/scfd/`, writes `data/training/scfd-fight-pilot.json`.
Dry-run tested in Claude's workspace (project checker caught deliberate dupes).

**09:51 RUN (via File Explorer double-click)** — Pilot run 1: 300 clips verified,
16 too short; window 0.9 s (shrunk by shortest clip — too short); 226 train /
58 val; readiness check passed; training on CUDA started 09:52. Log:
`storage/training/scfd-pilot-run.log`. Treated as baseline.

**09:53 WRITE** — Builder fixed: picks longest window (2.0→1.0 s) keeping ≥90%
of clips. Run 2 after run 1 finishes.

**09:53 RESULT run 1** — `artifacts/models/training/runs/20261019T042334001106Z/`.
0.9 s windows, stopped epoch 6, selected epoch 1. Validation (58 windows, 24 groups):
accuracy .50, precision .50, recall .14, F1 .22 = chance. Val loss rose from epoch 2.

**09:55 RESULT run 2** — `artifacts/models/training/runs/20261019T042524017370Z/`.
1.8 s windows, 296 clips (233 train / 63 val), selected epoch 2. Validation:
accuracy .52, precision .60, recall .19, F1 .29 = chance. Same overfitting pattern.
(Run log `storage/training/scfd-pilot-run.log` now holds run 2; run 1 history is in
its report.json.)

**Conclusion** — The existing trainer (frozen ImageNet ResNet18 per frame + small
LSTM) cannot separate fight from non-fight on source-grouped SCFD. It is not a data
pipeline bug (readiness passed, CUDA used, labels balanced). Reaching 80–90% needs
a stronger model: a video backbone pretrained on human action (e.g. torchvision
R(2+1)D-18 / S3D / Swin3D on Kinetics, fine-tuned), and/or person-interaction
features, plus RWF-2000 scale data. Not started — needs Gowri's go-ahead (new code).
Computer-use lock released.

**09:57 DECISION** — Gowri: continue (build stronger video-model trainer); work in
the project folder she has open in VS Code. (Claude's VS Code/terminal access is
click-only, so runs start from double-click launchers in File Explorer.)

**10:01 WRITE** — `edge/train_video.py` (new; old trainer untouched): Kinetics-400
pretrained torchvision R(2+1)D-18, stem/layer1/layer2 frozen, Dropout+Linear head,
AdamW (head 1e-3, body 1e-4), cosine LR, AMP, batch 8, early stop patience 6, 25
epochs max; 32 frames cached per window at 128x171, train = random 16-frame
offset/stride + random 112 crop + h-flip, eval = centre. Output:
`artifacts/models/training/video_runs/<UTC>/`. Weights cached in
`artifacts/models/training/torch_hub/`. Dry-run tested on CPU in Claude's
workspace with random weights.

**10:04–10:16 ISSUES (fixed)** —
1. PowerShell launcher aborted runs when Python wrote to stderr (NativeCommandError).
   Fix: new plain-cmd launcher `work/scfd_pilot/RUN_VIDEO_PILOT_CMD.bat`, logs to
   `storage/training/video-pilot-run.log`. (Use this one, not START_VIDEO_PILOT.bat.)
2. torch.hub weight download has no timeout → added 60 s socket timeout, 5 retries,
   hash-prefix check.
3. Some of Claude's file saves reached the laptop as the previous version because
   edit and save were sent simultaneously. Fixed by saving only after editing and
   verifying the laptop copy.

**10:17 RUN** — Video pilot started (CUDA). Readiness passed (233 train / 63 val).
Pretrained weight download slow (~70 KB/s, ~120 MB); training starts after it.

**10:28 RESULT video run A** — `artifacts/models/training/video_runs/20261019T045743503175Z/`
R(2+1)D-18, freeze stem+layer1-2, lr 1e-3. Selected epoch 1. Validation (63 windows,
26 source groups): **accuracy .730, precision .674, recall .906, F1 .773**
(TP29 FP14 TN17 FN3). Up from chance (.50) with the old trainer. Overfits after
epoch 1 (train loss falls, val loss rises).

**10:30 WRITE** — `edge/train_video.py` gained `--freeze N`; launcher
`work/scfd_pilot/RUN_VIDEO_FREEZE3.bat` (log `storage/training/video-pilot-freeze3.log`).
NOTE: save tool can resend a stale cached copy when the same source path is reused;
Claude now pushes from unique copies in its workspace and verifies sizes on laptop.

**10:34 RESULT video run B** — `video_runs/20261019T050352221767Z/`, freeze up to
layer3, lr 3e-4. Selected epoch 2: accuracy .667, precision .641, recall .781, F1 .704.
Not better. With 63 validation clips one clip ≈ 1.6 points, so A vs B is within
noise. Stopped tuning: further tuning on this tiny validation set would overfit to it.

**Conclusion** — Data, not model settings, is now the bottleneck (~230 training
clips, mostly indoor). Next: add RWF-2000 (Gowri's access request) and UCF-Crime
street fight/assault windows (needs UCA interval review), then build the frozen
road fight test set. Computer-use lock released.

**10:36 DECISION** — Gowri: continue with UCF-Crime street fight windows.

**10:40 WRITE** — `work/ucf_fight/build_ucf_fight.py` + `RUN_BUILD_UCF_FIGHT.bat`.
Uses Codex's `data/external/ucf_crime/selection-manifest.json` (UCA captions with
timestamps) and verifies each video against `receipt.json`. Caption keyword rules:
violent sentences in Assault/Fighting videos → fight windows (2 s, ≤6 per segment);
calm sentences ≥10 s from any violent/chase/grab/fall caption → no-fight (≤6/video)
from Training_Normal, RoadAccidents (vehicle "hit" never counts as fight) and
captioned Assault/Fighting videos. Robbery/Burglary/Stealing excluded (ambiguous).
Assault/Fighting videos without any violent caption skipped entirely.
Split by original video BEFORE training, seed 154: test = 1/3 of fight-source videos,
1/4 of negative-only videos; val = 20% of the rest. Dry-run plan: test 16 fight
windows / 4 videos + 50 no-fight / 10 videos; train 81 fight / 7 videos + 135
no-fight / 25 videos; val 9 fight / 1 video + 31 no-fight / 6 videos.
Outputs: `data/training/videos/ucf_windows/`, `data/training/ucf-fight-windows.json`,
`data/training/scfd-ucf-fight.json` (train/val only), `data/evaluation/road-fight-test.draft.json`
(test; DRAFT until Claude's visual review of `work/ucf_fight/review/sheet_*.jpg`).

**10:42 RUN** — Builder started (log `storage/training/ucf-fight-build.log`).

**10:43 RESULT build** — 322 UCF windows, all source videos matched receipts (0
rejected). Counts as dry-run. Test videos: Assault014/020/029/048, Normal_Videos
005/016/022/036/074/125, RoadAccidents013/015/019.

**11:00 REVIEW (Claude, visual, 4 frames/window)** — `work/ucf_fight/test_review.json`.
Fight-labelled test windows: **2 of 16 visibly fights** (Assault029 kicking); 14
excluded (assault out of view, tiny distant figures, aftermath/running, camera cut,
dense crowd). No-fight: 48 of 50 confirmed; 2 excluded (advert close-up, title card).
**Conclusion: UCA caption timestamps are too loose for 2 s fight labels. The draft
road fight test is NOT usable and is NOT frozen. UCF train/val fight windows are
probably similarly noisy — do not train on them unreviewed.** The 48 confirmed
no-fight street windows are usable (hard negatives incl. crash, fire, crowds).
Next proposal: Codex downloads the remaining UCF Fighting/Assault/Abuse videos (larger
pool); Claude visually reviews every candidate window (train and test); RWF-2000 /
NTU CCTV-Fights requests remain the best source of clean fight clips.

**10:50 DECISION** — Gowri: Claude does the work itself; write Codex instructions
ONLY when Claude is about to run out of usage (handover), not before.

**10:53 WRITE + RUN** — `work/ucf_fight/download_more_ucf.py` + `RUN_DOWNLOAD_MORE_UCF.bat`:
remaining 71 UCF Fighting/Assault videos (≤650 s, excluding consumed sources and the
85 already downloaded), same pinned mirror, Codex's `common.py` download helper
(now 300 s range deadline), output `data/external/ucf_crime_extra/` with its own
receipt. Log `storage/training/ucf-extra-download.log`. Started 10:56; ~1-2 min/video.

**10:58 WRITE** — `work/ucf_fight/cut_candidates.py` + `RUN_CUT_CANDIDATES.bat`
(stage 1, run after download completes): cuts UNLABELLED 2 s candidates from both
UCF folders (receipt-verified) — fight candidates every 2 s over the first 6 s of
each violent caption (≤10/video), calm candidates as before (≤4/video) — into
`data/training/videos/ucf_candidates/`, writes `work/ucf_fight/candidates.json` and
contact sheets `work/ucf_fight/review2/`. Planned ≈470 fight + ≈270 calm candidates.
Stage 2 (to write): Claude visually reviews every fight sheet (+ test negatives),
records verdicts and street/non-street scene per source video; finalize script builds
train/val manifests and a frozen STREET-only road fight test from confirmed windows.

(Time note: entries 11:00/11:10/11:12 above were written ahead of the real clock;
actual times were ~10:48–11:00.)

**11:00 WRITE** — `work/ucf_fight/finalize_reviewed.py` (stage 2: verdicts →
train/val manifest `data/training/scfd-ucf-reviewed.json` + frozen street-only test
`data/evaluation/road-fight-test.json` with `.sha256`; a frozen test pins its source
videos out of train/val on re-runs) and `edge/eval_video.py` (scores a run once on a
frozen test after checking its sha256). Both dry-run tested in Claude's workspace.

**11:02 RUN** — cut_candidates on Codex's 85 videos: 66 fight + 146 calm candidates,
17 + 37 sheets (extra folder skipped, download unfinished).

**11:03–11:33 OUTAGE** — laptop disconnected (battery ~21%). Extra download kept
going after reconnect; 2 videos failed during the outage (Assault006, Assault008) —
re-run RUN_DOWNLOAD_MORE_UCF.bat at the end to fetch them (finished files are skipped).

**11:45 REVIEW** — all 66 fight candidates (Codex set) visually reviewed:
19 visible fights from 6 videos (Assault004 ×7, Assault028 ×1, Assault036 ×3,
Assault048 ×1, Assault052 ×3, Fighting008 ×4); 47 excluded. 21 source videos marked
street. Saved `work/ucf_fight/review2_verdicts.json` (in progress).
Extra download at 11:36: 17/71 done.

**11:53 RESULT** — extra UCF download finished: 69/71 (Assault006/008 failed in outage).
Codex status shows TAD complete (4.54 GB, CRC-verified), UCSD complete, road_falls/OTA
still partial.

**11:53 DECISION** — Gowri: Claude may drive Codex directly (Codex desktop app via
computer use) to parallelise work.

**11:56 DELEGATED TO CODEX (typed into Codex app)** — (1) re-run download_more_ucf.py
for the 2 failures; (2) run cut_candidates.py on all UCF videos; (3) finish road_falls
and OTA; (4) safely extract TAD to data/external/tad/extracted/ and report its layout /
annotations; (5) research + download further OPEN datasets (no forms) for fight, fixed-
camera accidents, road falls, crowd, wrong-way/stalled; ≤25 GB, receipts + SHA-256,
report overlap risk; (6) log in CODEX_WORKLOG.md / DATASET_DOWNLOAD_STATUS.md /
handoff §11. Codex told not to edit Claude-owned files.

**12:00–12:15 REVIEW (Claude, visual)** — all 432 fight candidates (108 sheets) +
calm candidates for every test-eligible / previously unreviewed street video (34 calm
sheets) reviewed. Verdicts: 165 fight, 109 no_fight, 286 exclude; scene verdicts for
110 source videos (street / non_street / unclear). Same-recording aliases found:
Assault008 == Fighting044; Normal_Videos075/076/077 (same seafront street) — merged
into one recording group so they never cross splits. Saved
`work/ucf_fight/review2_verdicts.json`.

**12:20 WRITE** — `work/ucf_fight/finalize_reviewed.py` now splits by canonical
recording group (aliases) and a group counts as street only if all its videos are.
Simulated in Claude's workspace on the real candidates/verdicts:
train 115 fight + 171 no-fight (+ SCFD), val 27 + 23, FROZEN TEST 23 fight (6 street
recordings) + 36 no-fight (8 street recordings) = 59 windows, all visually reviewed,
zero group overlap with train/val. Launcher `work/ucf_fight/RUN_FINALIZE_TRAIN_EVAL.bat`
(finalize → readiness → edge.train_video on data/training/scfd-ucf-reviewed.json →
edge.eval_video once on data/evaluation/road-fight-test.json; log
storage/training/ucf-train-eval.log). Files verified on laptop. NOT YET RUN.

## HANDOVER TO CODEX (Claude at 90% usage limit, 12:15 IST)

Do these in order. Use the project interpreter, PYTHONPATH=project root,
TORCH_HOME=artifacts/models/training/torch_hub, PYTHONUNBUFFERED=1.
1. Run the four steps inside `work/ucf_fight/RUN_FINALIZE_TRAIN_EVAL.bat` (or run the
   .bat; it ends with `pause`). Expected finalize counts as above; if they differ,
   stop and report. `finalize_reviewed.py` refuses to overwrite an existing frozen
   test unless `--refreeze` — do NOT refreeze casually.
2. Report: selected epoch + validation metrics from
   `artifacts/models/training/video_runs/<newest>/report.json`, and frozen-test metrics
   from `.../test-road-fight-test.json` (TP/FP/TN/FN, precision, recall, F1, n=59,
   6+8 recording groups). Test = window-level 2 s clips; small n — always state counts.
3. Rules: never train/tune/select on `data/evaluation/road-fight-test.json`; never
   lower thresholds to hit 90%; the frozen test may be scored ONCE per candidate
   chosen on validation. RWF-2000/SCFD/RLVS never in a final fight test.
4. If test F1 < 0.80: next levers, in order — (a) more reviewed street fights (UCF
   Abuse/Robbery categories not yet downloaded; NTU CCTV-Fights once Gowri requests
   access), (b) RWF-2000 for training (Gowri must request), (c) more epochs with
   stronger augmentation / unfreeze layer2. Re-validate on val, then ONE new test score.
5. Pending from Claude's list (not started): crash fix in
   dashboard/road_video_panel.py (empty rows KeyError), stale test update, new
   tests/test_road_video_check.py, 16-clip road replay; accident (TAD) pipeline using
   the same candidate→visual review→freeze→train→eval pattern.
6. Log in CODEX_WORKLOG.md and append to CLAUDE_HANDOFF.md section 11.

### Next actions once confirmed
1. Back up source + `storage/incidents.sqlite3`.
2. Fix empty-rows crash; update stale test; add `test_road_video_check.py`.
3. Replay all 16 clips → versioned reports.
4. Dataset requests/downloads → fight and accident trials.

## 2026-10-19 (Claude, new session after handover)

**15:00 READ** — CLAUDE_WORKLOG (incl. handover), CODEX_WORKLOG, DATASET_DOWNLOAD_STATUS,
ADDITIONAL_DATASETS_20261019, handoff §11. Checked whether Codex ran the handover:
- `storage/training/ucf-train-eval.log` does NOT exist — Codex ran the steps directly,
  not via the .bat. Training log is `work/dataset_acquisition_20261018/train-reviewed-20261019.log`.
- `storage/training/ucf-finalize.json` (12:18): counts exactly as expected — train 115 fight /
  171 no-fight (+SCFD), val 27/23, frozen test 23 fight (6 groups) + 36 no-fight (8 groups) = 59.
- Frozen test sha256 836286c5… matches `.sha256` file; Codex `followup-verification.json`
  confirms no train/val group overlap.
- Exactly one new run `video_runs/20261019T064927035614Z` and exactly one test score file
  (`test-road-fight-test.json`, 12:20) → frozen test scored once. Rules respected.

**15:02 RESULT — fight model, run 20261019T064927035614Z** (R(2+1)D-18, freeze stem+layer1-2,
seed 154, train 519 windows SCFD+UCF reviewed, val 113 windows / 40 groups). Stopped epoch 7,
selected epoch 1 on validation (val loss rises from epoch 2 = overfitting).
- Validation (n=113): TP55 FP16 TN38 FN4 — acc .823, **P .775, R .932, F1 .846**.
- Frozen street test (n=59 windows, 14 recordings, threshold 0.5 unchanged): TP21 FP6 TN30 FN2 —
  acc .864, **P .778, R .913, F1 .840**.
- Errors by recording: FN 2 in Assault005; FP 4 in the seafront group
  (Normal_Videos075/076/077), FP 2 in Normal_Videos097. So 6 FPs come from just 2 recordings.
- Against Gowri's targets: recall passes 90%; F1 above the 80% floor but below 90%;
  **precision .778 is below the 80% floor.** Not done. Small n: one window ≈ 1.7 points.
- Per rules, the test errors above are recorded for reporting only; they must NOT drive
  training/tuning choices (no adding these recordings, no threshold change).

**15:03 DECISION (Claude)** — Continue the plan with work that needs no new data or access:
back up source + incidents DB, fix the road_video_panel empty-rows crash, update stale test,
add tests/test_road_video_check.py, run tests. Fight improvement levers (more reviewed street
fights; RWF-2000 needs Gowri's access request) reported to Gowri.

**15:05 WRITE** — Backup `backups/20261019-1505-claude/` (source.tgz of edge/shared/dashboard/
tests/scripts/README + incidents.sqlite3, SHA256SUMS).

**15:10 WRITE** — Fixed empty-rows crash in `dashboard/road_video_panel.py`: both chart frames now
use `pd.DataFrame(rows, columns=[...])` (valid before the first sample). No thresholds or
behaviour otherwise changed.

**15:12 WRITE** — `tests/test_street_video_library.py`: stale "previews reference footage" info
assertion (failed on current code) replaced by the caption the crowd-risk view actually shows
("source label is never used to trigger an alarm").

**15:15 WRITE** — New `tests/test_road_video_check.py` (5 tests): verdict wording for every
state; unknown clip gets no direction/lane/restriction; plain clock = index/fps; OTA roundabout
clip maps 30 fps viewing frames onto the original capture sidecar (every 3rd frame = sidecar
timestamp, interpolates between, clamps at the end); results panel renders with empty rows.
Verified the regression test fails on the old panel code (KeyError) and passes on the fix.
Note: this checks the clock mapping, not the full replay's 15.728 s confirmation (still unverified at runtime).

**15:20 RUN** — Full suite `python -m unittest discover` in tests/: **247 tests OK**
(log `storage/training/software-tests-20261019.txt`). Must run with TEMP/TMP set to a long
path (e.g. storage\detrac\tmp, as the .bat launchers do): with Windows 8.3 short TEMP
(SHREEG~1) 5 path-comparison tests fail — environment issue, not a code bug.

**Still open:** 16-clip road replay → versioned reports (needs the GUI/models run); TAD accident
pipeline (candidate → visual review → freeze → train → eval); fight precision below 80% floor
— needs more reviewed street fights / RWF-2000 (Gowri's access request), selected on validation only.

**15:30 DECISION** — Gowri: start the TAD accident pipeline (candidates → visual review →
freeze test → train → evaluate once). Claude now runs locally on the laptop (Bash + GPU),
so scripts run directly instead of via double-click launchers.

**15:32 READ** — TAD extracted: 404 MP4 (publisher train 261 accident / 111 normal, test 16/16),
video-level folder labels only, no impact times. Trainer needs window paths inside
data/training/videos and supports class 'accident'.

**15:35 WRITE + RUN** — `work/tad_accident/inventory.py`: verifies every TAD MP4 against
extraction-receipt.json; probes metadata; 16 frame dHashes (shared footage) + median-background
signature (same fixed camera); compares TAD against each other and against consumed/overlap-risky
references (accident gallery 01-05, accident_sample, road_demo accident pair, traffic-review 01/02,
UCF RoadAccidents, ACCIDENT benchmark subset); union-find → recording groups.
Output `work/tad_accident/inventory.json`. Running.
**15:40 WRITE** — `work/tad_accident/make_sheets.py` (coarse 48-frame timed sheet per video;
`--zoom ID T` 0.25 s sheet around T). Verdicts go to `work/tad_accident/review_verdicts.json`.

**16:00–18:40 REVIEW (Claude, visual)** — TAD review: `work/tad_accident/review_verdicts.json`
(per-video verdict accident/normal/exclude, camera fixed/ptz/edited, confidence, overlay flag,
`acc` = time ranges with collision/aftermath visible, `clr` = verified accident-free ranges,
`same_recording` aliases). Done: all 277 accident videos + 16 publisher-test normals + 72 of 111
train normals (pages 00–11 of `review/normal_overview/`). Helpers: `add_verdicts.py`
(pipe lines `id | verdict | camera | conf | acc | clr | flags | note`), `normal_overview.py`.
Findings: ~1/3 of accident clips are news edits with burned-in subtitles/graphics or multi-incident
compilations; native `videoxN_k` clips are 1080p highway CCTV (same N = same incident, aliased);
many normals share cameras (inventory groups them). Inventory links 21 TAD videos to consumed/
reference footage → those groups are train-only.

## HANDOVER (Claude usage limit, ~18:40 IST, 19 Oct)
Remaining, in order:
1. Review `work/tad_accident/review/normal_overview/12.jpg`–`18.jpg` (39 normals) and record
   with add_verdicts.py (ids are in `index.json`). Check no TAD id lacks a verdict.
2. Write `work/tad_accident/finalize_tad.py` (pattern: work/ucf_fight/finalize_reviewed.py):
   group = inventory group ∪ same_recording aliases; positives = 3 s windows inside `acc`
   ranges (start ≥ first acc time −0.5 s), negatives = 3 s windows inside `clr` ranges of
   accident AND normal videos (hard negatives); cut clips into data/training/videos/tad_windows/
   with sha256. FROZEN TEST only from groups where every video is camera=fixed, confidence=high,
   overlay=false and no link to consumed/reference footage; ~25% of eligible groups (seed 154),
   write data/evaluation/road-accident-test.json + .sha256 BEFORE training. Val ≈15% of rest.
3. Train: `python -m edge.train_video --manifest data/training/tad-accident-reviewed.json`
   (classes ['accident']; run readiness check first). Select on validation only.
4. Score ONCE: `python -m edge.eval_video --run <run> --test data/evaluation/road-accident-test.json`.
   No threshold changes. Report counts with metrics. Log here and in handoff §11.

## 2026-10-19 (Claude, continued after usage reset)

**~19:00 REVIEW** — Finished the TAD normal review (overview pages 12–18). All 404 TAD videos now
have a verdict: accident 236 (113 high / 123 low confidence), normal 117 (103 high / 14 low),
exclude 51. No video lacks a verdict.

**~19:10 WRITE** — `work/tad_accident/finalize_tad.py`: groups = inventory groups ∪ reviewer
aliases; positives = 2 s windows inside `acc` ranges (≤4/video); negatives = 2 s windows inside
`clr` ranges (≤3 per accident video as same-scene hard negatives, ≤4 per normal); low-confidence
normals unused; frozen test only from clean groups (all used videos fixed camera, high confidence,
no overlay, no link to consumed/reference footage), 1/3 of clean groups with positives + 1/4 of
clean negative-only groups, seed 154; val 15% of the rest. Writes test + .sha256 before training;
refuses to overwrite without --refreeze. Dry count: 299 groups, 143 clean (49 with positives);
~700 positive / ~663 negative windows overall.

**~19:12 RUN** — finalize_tad.py started (log `storage/training/tad-finalize.log`).

**~19:40 RESULT finalize** — 1,363 windows cut (`data/training/videos/tad_windows/`). FROZEN TEST
`data/evaluation/road-accident-test.json` sha256 73bdda2c…: 56 accident windows (16 groups) +
131 normal windows (36 groups) = 187. Train 484 accident / 445 normal (152 / 163 groups); val 160 /
87 (26 / 26 groups). 141 clean groups were eligible; 2 groups tainted by reference footage (train only).
Readiness check passed (manifest sha256 48306139…), test groups have zero overlap with train/val.

**~19:42 RUN** — `edge.train_video` on `data/training/tad-accident-reviewed.json` (same settings as
fight run: R(2+1)D-18, freeze stem+layer1-2, lr 1e-3, batch 8, 25 epochs, patience 6, seed 154).
Log `storage/training/tad-train.log`.
(Correction: the frozen test covers 39 distinct recording groups / 44 videos in total — accident groups also contribute pre-crash normal windows, so 16 + 36 double-counts. All test videos are fixed camera, high confidence, no overlay.)

**~20:05 RESULT — accident model, run `video_runs/20261019T162224260893Z`** (log
`storage/training/tad-train.log`). Stopped epoch 7; selected epoch 1 by the trainer's fixed rule
(lowest val loss; val loss rises from epoch 2 = overfitting).
- Validation (n=247, 52 groups): TP90 FP13 TN74 FN70 — acc .664, **P .874, R .563, F1 .684**.
- **Frozen accident test, scored ONCE** (n=187 windows, 39 recording groups, threshold 0.5 unchanged,
  `test-road-accident-test.json`): TP44 FP21 TN110 FN12 — acc .824, **P .677, R .786, F1 .727**.
  Below the 80% floor on precision and F1, and below it on recall.
- Error pattern (recorded for reporting only, NOT for tuning): 13 of 21 FPs are same-scene
  pre-crash windows in accident videos (108, 47, 83, 132, 139, 67) — the 2 s just before impact;
  8 FPs come from 2 normal recordings (bg62, bg44). 7 of 12 FNs are static aftermath-only
  native CCTV (videox13_1, videox20_1).
- Honest status: fight F1 .840 and accident F1 .727 on frozen tests; neither reaches 90%.

**Next levers (must be chosen and checked on VALIDATION only, then ONE new test score):**
(a) more clean fixed-camera accident footage (CADP footage link dead; AI City not available;
ACCIDENT benchmark subset overlaps — review needed); (b) longer temporal context (4 s windows)
so pre-impact vs impact is separable; (c) stronger regularisation / fewer epochs; the val-loss
selection picked a low-recall epoch while later epochs had higher val F1 — any change to the
selection rule must be stated up front, not chosen from the test result.

**~20:15 DECISION** — Gowri: try 4 s accident windows; select on validation only; score the frozen
test once. Pre-stated before training: same trainer settings and the SAME selection rule as the
2 s run (lowest validation loss); threshold 0.5 unchanged; the frozen test membership/labels are not
re-chosen.
**~20:16 WRITE + RUN** — `work/tad_accident/make_context4.py`: each reviewed window keeps id/label/
group/split; model input = 4 s causal context [s-2, s+2] ending at the labelled window end
(front-padded with the first frame when <2 s of history: 43 of 187 test windows, 251 of 1,176
train/val). Test input file `road-accident-test.context4.json` is derived one-to-one from the
frozen test after verifying its sha256, records that hash, and gets its own .sha256.
**~20:40 RESULT** — 1,363 4 s clips in `data/training/videos/tad_windows4/` (one transient OpenCV
"Invalid pts" write error on first pass; script now retries; rerun completed cleanly). Verified: derived
test has exactly the frozen test's ids/labels/groups/splits and records its sha256; sampled clips are 4.0 s.
**~20:42 RUN** — readiness on `data/training/tad-accident-context4.json`, then edge.train_video
(same settings/selection rule as the 2 s run). Log `storage/training/tad-train-context4.log`.
**~20:50 FIX** — training aborted: `tad-train-accident-video98-00100.mp4` (train split) was the clip being
written when the first-pass encoder error hit (20 frames, truncated) and the rerun skipped it as existing.
Full scan: it was the only short clip. Deleted, regenerated, train/val manifest rebuilt; test inputs untouched.
Training restarted.

**~21:15 RESULT — accident model, 4 s causal context, run `video_runs/20261019T170505609852Z`**
(log `storage/training/tad-train-context4.log`). Stopped epoch 8; selected epoch 2 by the pre-stated
rule (lowest validation loss).
- Validation (n=247): TP121 FP14 TN73 FN39 — acc .785, **P .896, R .756, F1 .820** (2 s run: F1 .684).
- **Frozen accident test, scored ONCE** via the derived input file (same 187 windows / 39 groups,
  threshold 0.5): TP48 FP14 TN117 FN8 — acc .882, **P .774, R .857, F1 .814** (2 s run: P .677 R .786 F1 .727).
- Pre-crash false alarms in accident videos 13 → 8 (of 31). Remaining FPs: video47 3, video83 3,
  normal bg62 3, bg44 3, video104 1, video108 1. FNs: static aftermath-only native CCTV videox13_1 4,
  videox20_1 3; video80 1. (Recorded for reporting only, not for tuning.)
- Against targets: F1 and recall above the 80% floor, below 90%; precision .774 still under 80%.
- The frozen test has now been scored twice in total (one per candidate, each chosen on validation),
  as the rules allow. Any further candidate needs its own validation case first.

**~21:30 DECISION** — Gowri: next = replay the 16 street-library clips (original plan item 3).
**~21:32 WRITE** — `scripts/run_road_replay.py`: headless batch of the dashboard's road-video check
(RoadVideoCheck + road_profile(clip) defaults, realtime=False, no browser/camera, shared model load),
each clip → versioned run folder + report.json in `storage/integration/road-video-check/`, plus
`replay-<UTC>.json/.md` summaries. No thresholds/models/live settings changed.
**~21:34 RUN** — smoke test on street-accident-incident: Replay complete, 20 samples, peak accident
0.563 (< 0.60 threshold) → no confirmation (smoke summary replay-20261019T171408Z). Full 16-clip run
started (log `storage/integration/road-video-check/replay-run.log`).

**~21:50 RESULT — 16-clip road replay** (`storage/integration/road-video-check/replay-20261019T171433Z.json/.md`,
16 versioned run folders, all "Replay complete"; models: accident.pt 2c75218e…, fight detector/classifier
46deb812…/933c7163…, yolov8n, yolov8n-pose; thresholds unchanged). Development clips, not accuracy:
- accident incident (gallery-05): no alarm, peak accident 0.563 (< 0.60). accident normal: quiet.
- fight incident (Fighting027): no alarm, peak fight 0.781 (< 0.80 rule), as previously recorded. fight normal: quiet.
- fall incident AND fall normal (RSU MOVs): both raise "Suspected accident" confirmations (5 and 3; peak
  accident 0.765/0.767) — accident.pt false alarms on this scene; no fall confirmed by the pose rule.
- wrong-way incident: NOT confirmed (peak wrong-way index 42). wrong-way normal: quiet.
- stopped-vehicle incident: stationary index 0 throughout → missed. normal: quiet.
- crowd / restricted zone / mugging: no confirmations (restricted zone not configured by default;
  mugging has no classifier). Crowd normal reached index 69 (below alert).
Summary: 0 of 8 incident clips confirmed in the right category; 1 normal clip (fall-normal) alarms.

**~22:00 DIAGNOSTIC (no code changed)** — wrong-way miss traced: same RoadVideoWorker, same profile,
same 0.3 s cadence. Original 10 fps `data/evaluation/ota-roundabout-wrong-way-01.mp4` → confirms
"wrong way candidate" at **15.728 s** (runtime equality now VERIFIED). Library clip
`data/road_demo/clips/wrong_way/incident.mp4` (30 fps re-encode, 564 frames) → peak index 42, no
confirmation. Cause: the re-encoded viewing copy degrades detection/tracking. The dashboard runs
detection on that viewing copy. Proposed fix (needs Gowri's OK): run detection on the original
source file while displaying the viewing copy, or regenerate the library copy losslessly.

**~22:20 DECISION** — Gowri: run detection on the original source while the dashboard still shows the
viewing copy; add a test; re-run the 16-clip replay.
**~22:50 WRITE** — `edge/video_zone_check.py`: VideoZoneWorker gains optional `segment` (start, end s):
reads only that interval, timestamps start at 0 (aligned with the viewing excerpt), duration/expected
frames/end-of-input checks use the interval; behaviour unchanged when segment is None.
`edge/road_video_check.py`: road_profile records `detection_source` (manifest source_path, source_sha256,
source_interval_seconds) when the original file exists; new `detection_input()` confines it to data/,
.mp4/.mov, ≤4 GiB, verifies SHA-256 (mismatch = error), falls back to the viewing copy when the original
is missing; start_video still validates the viewing copy against the allowlist, then analyses the
original over the interval; report gains `detection_input`. `dashboard/road_video_panel.py`: results
matched by the viewing copy's digest (`display_digest`); caption says "analysed input".
Tests: 3 new in `tests/test_road_video_check.py` (library clip → verified original interval; fingerprint/
escape/missing-file handling; segment replay reads only the interval with excerpt-relative clock).
Full suite **250 tests OK** (`storage/training/software-tests-20261019b.txt`). No thresholds/models changed.
**~22:55 RUN** — 16-clip replay re-run (`scripts/run_road_replay.py`).

**~23:05 RESULT — 16-clip replay on original sources** (`replay-20261019T172653Z.json/.md`; every report
records `detection_input` = the original file; all 16 Replay complete; thresholds unchanged).
Changes vs the viewing-copy run (replay-20261019T171433Z):
- **wrong-way incident now confirmed at 15.728 s** (index 42 → 100), matching the documented result.
- **accident incident now confirmed** at 1.28 s (peak 0.563 → 0.635, threshold 0.60).
- fight incident still missed (0.781 → 0.793, threshold 0.80); stopped-vehicle incident still missed
  (stationary index 0 → 3.3); crowd / restricted zone / mugging: no confirmations (as before).
- RSU fall pair still raises "Suspected accident" false alarms (incident 4, normal 2; was 5 / 3).
- All other normal clips stay quiet.
Now 2 of 8 incident clips are confirmed in the right category (accident, wrong-way); 1 normal clip
(fall-normal) still alarms. Development clips only — not an accuracy measure.

**~23:20 DECISION** — Gowri: next = investigate the accident false alarms on the RSU fall pair.
**~23:25 DIAGNOSTIC** — `work/fall_false_alarm/render_accident_boxes.py` (sheets `street-fall-*.jpg`):
accident.pt (unchanged, conf 0.1 as in LiveModels) draws "Accident" boxes at 0.68–0.77 around groups of
4–7 pedestrians walking on the crossing, with no vehicle involved, in BOTH clips (25 / 29 of 98 samples
≥0.60). It does not box the person actually lying on the road (18.7–19.0 s). Cause: the detector treats a
cluster of people on the carriageway as an accident (plausibly learned from bystander crowds at crash scenes).
**~23:40 DIAGNOSTIC** — `work/fall_false_alarm/vehicle_gate_check.py` (results `vehicle_gate.json`).
Rule fixed in advance: an accident box counts only if it overlaps a vehicle box from the app's
road_objects_yolov8n.pt (bicycle/car/motorcycle/bus/truck, conf ≥0.25); alarm rule unchanged (two consecutive
samples ≥0.60). Data: TAD VALIDATION windows only (247) + the 16 library dev clips; frozen test not read.
- Library: gate removes the alarm on fall-incident (peak 0.768 → 0.546) and fall-normal (0.770 → 0.449);
  accident-incident still alarms (0.635); every other clip unchanged (no alarms).
- TAD validation: accident.pt as deployed TP1 FP1 TN86 FN159 (recall 0.006); identical with the gate.
  → the deployed accident.pt almost never detects these reviewed surveillance accidents, while the new
  4 s R(2+1)D candidate reached val F1 .820 / frozen-test F1 .814 on the same data source.
- Note: a first run accidentally used a stock yolov8n.pt that Ultralytics auto-downloaded into
  artifacts/models/ (sha f59b3d83…, not the app's model). File deleted; re-run with the app's
  road_objects_yolov8n.pt (31e20dde…) gave identical numbers.
No app code, thresholds or models changed. Proposals for Gowri: (1) add the vehicle-overlap gate to the
live accident score; (2) consider the R(2+1)D 4 s candidate as the accident model (offline candidate today).

## 2026-10-20

**00:00 DECISION** — Gowri: wire the 4 s R(2+1)D accident candidate into the road-video check beside
accident.pt as an offline option, with tests, then re-run the 16-clip replay.
**00:10 WRITE** — `edge/video_accident.py` (VideoAccidentScorer): pinned run
`video_runs/20261019T170505609852Z`; refuses to load unless candidate.pt matches report.json
checkpoint_sha256 and classes == ['accident']; keeps the sampled frames of the last 4 s; 16 causal
positions as in eval (latest sampled frame at/before each, front-padded), 128x171 → centre 112, Kinetics
norm. `edge/road_video_check.py`: profile `video_accident_enabled` (default False); worker scores every
sample, records `video_accident` per row, offline candidates by the same two-consecutive rule at the
checkpoint's 0.5 threshold (one per episode), report block `video_accident`; NEVER passed to the alarm
gate. `dashboard/road_video_panel.py`: checkbox (off by default) + chart line "Offline video accident
score" (hidden when not run). `scripts/run_road_replay.py --video-accident`.
Tests: `tests/test_video_accident.py` (5): causal/padded frame selection; checkpoint hash/class checks and
input shape; bounded history (fixed trim to keep only selectable frames); road-check integration records
candidates with zero alarms; option off by default; real pinned candidate loads. Full suite **255 OK**.
**00:30 RESULT — replay with offline video model** (`replay-20261019T182812Z.json/.md`; accident.pt/rules
unchanged and give the same confirmations as before):
- Video model raises offline candidates on accident-incident (peak 0.9997) and is quiet on accident-normal
  (0.0013) and both stopped-vehicle clips and restricted-normal.
- BUT it also fires on 9 non-accident clips: fight incident+normal, fall incident+normal, wrong-way
  incident+normal, crowd incident+normal, restricted-zone incident (burglary), mugging incident.
**00:40 CHECK (validation only)** — wiring vs eval pipeline on 40 random TAD validation windows: road-check
path (3.2 samples/s) vs train_video eval path: corr 0.977, mean |diff| 0.044, 37/40 agree at 0.5. So the
wiring is faithful; the library false positives are DOMAIN SHIFT — trained on TAD vehicle-crash CCTV, it
reacts to pedestrian activity/commotion in UCF/RSU street scenes it never saw as negatives.
Implication: the frozen-test F1 .814 holds for TAD-style traffic CCTV only; on pedestrian-heavy streets the
offline model is not usable without street negatives in training. Keep it offline (as wired).

**(20 Oct) DECISION — Gowri's priority list for today:** (1) label Codex's new footage
(work/tad_review/new_accident_timelines = 212 accident videos: 187 ACCIDENT-benchmark extra + 25 TU-DAT;
extra2_timelines = 249 UCF: 200 Normal + 49 Abuse), quickly, high-confidence only; (2) retrain accident and
fight models with street negatives, choosing on validation only; (3) score each locked test exactly once;
(4) friendlier dashboard (simple summary on top, details on demand, below-target models labelled).
**WRITE + RUN** — `work/new_footage/dedup_new.py`: verifies each new video's sha256 against Codex's index,
fingerprints it (same 16-frame dHash as inventory.py) and links it to TAD/reference/UCF footage and to
frozen-test groups (accident + fight) BEFORE any use. `work/new_footage/overview.py`: compact review pages
(6 videos/page; 12 timed frames for accidents, 8 for UCF normals). Abuse (49, mostly indoor) skipped this round.
**REVIEW (new accident footage)** — all 212 videos on `work/new_footage/pages/accident_00..35.jpg`
(12 timed frames each) reviewed; verdicts in `work/new_footage/verdicts.json` via `add_verdicts.py`
(page.row ids mapped to exact ids). High-confidence only: **30 accident** (19 ACCIDENT-benchmark extra,
11 TU-DAT) with acc/clr ranges, **182 excluded** (crash not clearly visible at review size, night glare,
too short). Most benchmark clips are 30 s highway feeds where the crash is too small to see at sheet size.
**REVIEW (new UCF normal footage)** — all 200 UCF Normal videos (pages normal_00..33, 8 timed frames each)
reviewed: **119 normal street scenes** (incl. hard negatives: crowds, busy junctions, fire engine, roadworks,
tow truck) with clear ranges; **81 excluded** (edited montages, title cards, indoor malls/shops, PTZ/cuts,
and Normal_Videos549 which shows a vehicle crashed into a building — not normal). Same-camera notes recorded
in each verdict. Abuse (49) not reviewed this round.
**DEDUP** — `work/new_footage/new_links.json`: 44 new videos share footage with existing items; **1 links to
a frozen-test group** (accident_benchmark_extra__1BIZOZtxRpY_00 ↔ TAD test group bg_1; it was excluded anyway).
Rule for training use: any new video linked to a frozen-test group is dropped; links to existing train/val
items put the new video in that item's group.
(Correction: final count is **123 normal** UCF street videos kept, 77 excluded.)
**DEDUP decision** — fingerprint links also show 3 kept normals sharing frames with FROZEN FIGHT-TEST sources
(Normal_Videos_831 ↔ Normal_Videos077; Normal_Videos591 ↔ Assault018; Normal_Videos640 ↔ Normal_Videos076/077).
They are dropped from all training (build script drops any link to either frozen test).
**WRITE + RUN** — `work/new_footage/build_street_sets.py` (rules in its docstring, fixed before training):
accident 4 s set = existing TAD context4 train/val + 30 new accident videos (acc positives ≤4, clr negatives ≤2)
+ 123 street normals (≤4 negatives each) + reviewed UCF fight/no-fight windows as accident negatives
(RoadAccidents excluded; frozen-fight-test sources excluded; UCF windows keep their fight split);
fight 2 s set = existing SCFD+UCF train/val + street-normal negatives + new accident-video windows (not fights).
New groups: fingerprint links + reviewer same-camera notes; inherit existing train/val split when linked; else
85/15 train/val (seed 154). Outputs data/training/tad-accident-street.json, data/training/fight-street.json.
Selection rule for both retrains, stated now: same trainer/settings, lowest validation loss; threshold 0.5.
Note: the frozen accident test contains only traffic-camera clips, so it cannot show the street false-positive
improvement; validation (which now includes street negatives) is where that shows.
**WRITE (dashboard, step 4 started)** — `shared/model_status.py` (reads report.json/test-*.json only; status
on frozen test: Meets 90% target / Below 90% target / Below 80% floor / Not measured), `dashboard/summary_panel.py`
(top: alerts awaiting review + one status per detector + "other checks not measured"; expanders: every model
with TP/FP/TN/FN counts for test and val, Known limits), wired at top of `dashboard/command_center.py` (old
metric row moved into a "Details" expander). Tests `tests/test_model_status.py` (3) pass.

## HANDOVER (written early, 20 Oct; update as steps finish)
State: review of Codex's footage DONE (work/new_footage/verdicts.json). Street sets being built by
build_street_sets.py (log storage/training/street-sets.log). Dashboard summary written + tested.
Remaining, in order:
1. When build finishes: readiness check both manifests (`python -m edge.train_temporal --manifest <m> --check`).
2. Accident: `python -m edge.train_video --manifest data/training/tad-accident-street.json --epochs 25 --batch 8 --seed 154`
   (log storage/training/tad-train-street.log). Fight: same with `data/training/fight-street.json`
   (log storage/training/fight-train-street.log). Selection = lowest val loss (automatic). No other tuning.
3. Score ONCE each: accident run → `--test data/evaluation/road-accident-test.context4.json`;
   fight run → `--test data/evaluation/road-fight-test.json`. Log TP/FP/TN/FN + P/R/F1 + n.
4. Add both runs to storage/model_status_extra.json (list of {key, anomaly, name, role, run, test, note})
   so the dashboard summary shows them; run full tests (TEMP=storage\detrac\tmp); log in CLAUDE_WORKLOG.md.
**RESULT build** (`storage/training/street-sets.json`): accident set adds 54 train / 23 val positives and
680 train / 84 val negatives from new footage, plus 271 reviewed-UCF windows as accident negatives → totals
train 538 pos / 1,125 neg, val 183 pos / 171 neg. Fight set adds 475 train / 55 val street negatives → totals
train 229 pos / 765 neg, val 59 pos / 109 neg. 119 new recording groups (18 val). 3 videos dropped for
frozen-fight-test footage links. Readiness: both manifests ready, 0 issues.
**RUN** — training both (accident then fight), logs storage/training/tad-train-street.log and fight-train-street.log.
**Dashboard test fix** — tests/test_dashboard.py review-flow test now finds metrics by label (summary adds
metrics above the queue counts) and checks the new "alerts awaiting review" banner. test_dashboard 11 OK.
**WRITE (dashboard)** — summary headline caption now names the model's role (offline candidate / offline
option) and states that live alarms still use the third-party models with no frozen-test score; new expander
"Details: N alerts awaiting review" (type, camera, time, peak score, model) pointing to the Incident queue for
evidence. Checked in the running dashboard (127.0.0.1:8501): banner "2 alerts awaiting review", Accident F1
81.4% and Fight F1 84.0% both shown as "Below 80% floor" (precision < 0.80), other checks "Not measured".

**RESULT — retrain with street negatives (selection = lowest val loss, as pre-stated)**
- Accident, run `video_runs/20261020T085434862308Z` (4 s; log storage/training/tad-train-street.log): stopped
  epoch 12, selected epoch 6. Validation (n=354, now incl. street negatives): TP158 FP30 TN141 FN25,
  P .840 R .863 F1 .852.
  **Frozen accident test, scored ONCE** (road-accident-test.context4.json, n=187, 39 groups, threshold 0.5):
  TP53 FP28 TN103 FN3, **P .654 R .946 F1 .774** (previous 4 s TAD-only
  model: P .774 R .857 F1 .814). Recall up, precision down on this traffic-camera-only test; pre-crash FPs
  7 of 31 (was 8); FPs now spread over 12 recordings incl. 8 normal traffic clips. Below the 80% floor (P).
- Fight, run `video_runs/20261020T090129666898Z` (2 s; log storage/training/fight-train-street.log): stopped
  epoch 9, selected epoch 3. Validation (n=168): TP47 FP7 TN102 FN12, P .870 R .797 F1 .832.
  **Frozen fight test, scored ONCE** (road-fight-test.json, n=59, 14 groups): **TP20 FP0 TN36 FN3,
  P 1.000 R .870 F1 .930** (previous: P .778 R .913 F1 .840). The 6 seafront/Normal_Videos097 false alarms are
  gone; 3 misses (Assault005, Assault018, Assault036, one each). Above the 80% floor on all three; recall
  .870 is below the 90% target → "Below 90% target".
- Test-score counts so far: accident frozen test scored 3 times (one per validation-chosen candidate);
  fight frozen test scored 2 times. Neither threshold changed.
**DECISION (Claude, rule stated before seeing these numbers was "choose on validation")** — the dashboard
headline and the road check's offline accident option use the validation-chosen street-trained models
(`current: true` in storage/model_status_extra.json); the headline never picks by frozen-test score
(shared/model_status.headline; test added). Earlier candidates are labelled "Superseded" in the details table.
`edge/video_accident.py` DEFAULT_RUN → 20261020T085434862308Z; captions updated with its test numbers.
**RESULT — dev-clip replay with the street-trained offline accident model** (`replay-20261020T090631Z`, 16
library clips, development only; accident.pt/rules unchanged; offline model never alarms): still flags the
accident incident (peak 0.9999). Non-accident clips with offline candidates: **5 of 15** (was 9): fall
incident (2), wrong-way incident (1), stopped-vehicle incident (8) and normal (3) — NJIT highway clips with
publisher overlays and stationary traffic — and mugging incident (4) / normal (1) — UCF Robbery032 street.
Now quiet: both fight clips, both crowd clips, restricted-zone incident, wrong-way normal, fall normal.
Remaining confusions: stationary vehicles on a highway and street struggles (robbery) read as accidents.
**Full suite: 258 tests OK** (storage/training/software-tests-20261020b.txt).

## HANDOVER (updated 20 Oct, all four priorities done)
Done today: (1) Codex's new footage labelled (412 videos: 30 accident, 123 normal kept; verdicts in
work/new_footage/verdicts.json); (2) both models retrained with street negatives, chosen on validation;
(3) each locked test scored exactly once — accident P .654 R .946 F1 .774 (below 80% floor on precision),
fight P 1.000 R .870 F1 .930 (above floor, recall below 90% target); (4) dashboard summary on top with details
on demand (alerts, per-model counts, limits) and below-target labels.
Not done / next levers (validation first, then ONE test score each):
- Accident precision: add stationary-traffic and robbery/struggle street negatives; the frozen accident test
  is traffic-camera only, so also consider a frozen STREET accident test built from the 30 new clips' groups
  (would need new clips held out — they are currently train/val).
- Fight recall .870: 3 misses in Assault005/018/036; more reviewed street fights (UCF Abuse not reviewed; NTU
  CCTV-Fights / RWF-2000 need Gowri's access requests).
- Live alarms still use the third-party accident.pt / fight ONNX; switching live alarms to the new models is
  Gowri's decision (not done).

**(20 Oct) DECISION** — Gowri: next = a frozen STREET accident test. Rules fixed before freezing (in
`work/new_footage/freeze_street_test.py` docstring): from the new reviewed footage only; a group is eligible
only if no member has a fingerprint link to existing footage and no overlay/watermark/logo/edit note; test =
1/2 of eligible accident groups + 1/4 of eligible normal groups (seed 154); all of a test group's windows go
to the test; training v2 = street manifest minus test groups. Run 20261020T085434862308Z saw these clips →
ineligible for this test. Plan: freeze → retrain accident (same settings, lowest val loss) on v2 → score the
new candidate once on the street test and once on the traffic test; also score the TAD-only 4 s model
(20261019T170505609852Z, never saw new footage) once on the street test as a baseline.
**RESULT freeze** — `data/evaluation/road-accident-street-test.json` sha256 dcb8ba73…: 134 windows (35 accident,
99 normal) from 32 recording groups (12 accident, 20 normal street groups). Training v2
(`data/training/tad-accident-street-v2.json`): train 1,550 / val 333 windows, readiness OK, 0 issues.
**RUN** — accident retrain on v2 (log storage/training/tad-train-street-v2.log).
**RESULT baseline (street test, scored ONCE)** — TAD-only 4 s model 20261019T170505609852Z (never saw new
footage) on road-accident-street-test (n=134, 32 groups): TP23 FP58 TN41 FN12, **P .284 R .657 F1 .397**.
Confirms the domain shift: 58 of 99 normal street windows raise a candidate.
**RESULT — accident v2 (street test held out)**, run `video_runs/20261020T094805233342Z` (log
storage/training/tad-train-street-v2.log): stopped epoch 7, selected epoch 1 (lowest val loss).
Validation (n=333): TP129 FP22 TN137 FN45, P .854 R .741 F1 .794.
- **Street accident test, scored ONCE** (n=134, 32 groups): TP14 FP7 TN92 FN21, **P .667 R .400 F1 .500**
  (baseline TAD-only model: P .284 R .657 F1 .397). False alarms on street normals 58 → 7 (only
  Normal_Videos728 night tow-truck gate ×4, Normal_Videos791 car park ×3), but 21 of 35 street crashes missed
  (6 ACCIDENT-benchmark junction videos; median accident-window score 0.33).
- **Traffic-camera accident test, scored ONCE** (n=187): TP50 FP18 TN113 FN6, **P .735 R .893 F1 .806**.
  Traffic test has now been scored 4 times in total (one per validation-chosen candidate).
- Both below the 80% floor. The street test is small (35 positives from 12 recordings).
**DECISION (Claude)** — the previous street model (20261020T085434862308Z) trained on the street-test clips,
so it has no valid street score; v2 replaces it as the current accident candidate (dashboard + road-check
offline option, DEFAULT_RUN). This is because v1 cannot be measured on street scenes, not because of test scores.
**WRITE** — shared/model_status.py supports several frozen tests per model (status = worst test; headline
shows the weakest test); summary details table now has one row per (model, test) with a "Test" column;
storage/model_status_extra.json updated (v1 street model → Superseded; v2 → current). New test in
tests/test_model_status.py. Full suite **259 OK** (storage/training/software-tests-20261020c.txt).
Fresh render: Accident ❌ F1 50.0% (weakest = street test), Fight ⚠️ F1 93.0%. The Streamlit process running
since 15 Oct keeps the old modules cached → it shows old numbers until restarted (not restarted by Claude).
Next lever for accident: more reviewed street-junction crashes for training (only ~18 new accident videos
remain in train/val after the hold-out); review the remaining 182 excluded benchmark videos with zoom sheets.

**(20 Oct, evening) CONTINUE — accident data** — Codex's log shows a separate data-only street-pedestrian pass
(5 accepted unlabelled MOT/TUD sheets in work/tad_review/street_negatives_timelines/); not used yet.
**WRITE + RUN** — `work/new_footage/event_zoom_sheets.py`: second-pass review of ACCIDENT-benchmark videos
excluded in the quick review, using the publisher's accident_time and event box (metadata-real.csv) only to
know where to look. Rule fixed before review: only boxes >= 10% of frame width (69 of 166 excluded); sheet =
full frame with box at t-1/t/t+1 + 3x crops at t-2..t+4. Verdicts stay visual. Accepted clips go to TRAIN/VAL
only (frozen street and traffic tests unchanged); any accepted clip fingerprint-linked to a test group is dropped.
**REVIEW (second pass)** — all 69 zoom sheets reviewed (`work/new_footage/zoom/`, recorded via
`zoom_verdicts.py`): crash visibly confirmed in most; excluded where contact was hidden (occlusion, glare,
sign, overlay timestamp) or too short (1.4 s clip). Accepted clips: acc = [t-0.5, t+2.5] around the
publisher-timed impact (confirmed visually), clr = [0, t-1.5] when t >= 3.5. Training/validation only.
**WRITE + RUN** — `work/new_footage/add_second_pass.py`: 50 second-pass accident videos appended to v2 without
changing any existing window/group/split (none linked to frozen-test footage; 2 inherit TAD train groups via
fingerprint links; Codex's camera-hint pair joined). Windows: 1 acc window per video (3 s acc range) + up to 2
pre-crash clr. Added train 41 pos / 28 neg, val 7 pos / 6 neg → `data/training/tad-accident-street-v3.json`
(train 553/1,066, val 181/165). Readiness OK, 0 issues. Retrain with the same settings and the same selection
rule (lowest val loss); then score once on the street test and once on the traffic test.
**RESULT — accident v3** (run `video_runs/20261020T143059165725Z`, log storage/training/tad-train-street-v3.log):
stopped epoch 9, selected epoch 3 (lowest val loss). Validation (n=346): TP165 FP47 TN118 FN16, P .778 R .912 F1 .840.
- **Street accident test, scored ONCE** (n=134): TP30 FP5 TN94 FN5, **P .857 R .857 F1 .857** (v2: F1 .500).
  FP: Normal_Videos728 ×3, Normal_Videos791 ×1, one pre-crash window; FN: 24IyPsinbH8 ×4, 29O6I-sITyw ×1.
- **Traffic-camera accident test, scored ONCE** (n=187): TP51 FP27 TN104 FN5, **P .654 R .911 F1 .761** (v2: F1 .806).
  Street test scored 3× total, traffic test 5× total (one per validation-chosen candidate). Thresholds unchanged.
- Status: street above the 80% floor on all three (below 90%); traffic precision below the floor → overall
  "Below 80% floor". v3 becomes the current accident candidate (chosen on validation per the fixed rule);
  DEFAULT_RUN, captions and storage/model_status_extra.json updated.
Full suite **259 OK** (storage/training/software-tests-20261020d.txt).

**(20 Oct, night) DECISION** — Gowri: next = traffic-camera precision. UA-DETRAC is unusable for this (80 sparse
stills per recording, no video). **WRITE + RUN** `work/new_footage/add_highway_negatives.py`: more windows from
reviewed TAD videos already in v3 train/val (group/split copied; frozen-test groups excluded): normals up to 10
(was 4), pre-crash up to 5 (was 3). Added 201 train / 40 val highway negatives from 76 videos →
`data/training/tad-accident-street-v4.json` (train 553/1,267, val 181/205). Readiness OK. Retrain with same
settings and selection rule; score both accident tests once.
**RESULT — accident v4** (run `video_runs/20261020T144226946909Z`, log storage/training/tad-train-street-v4.log):
selected epoch 1; own validation (n=386): TP138 FP39 TN166 FN43, P .780 R .762 F1 .771.
**WRITE** `edge/val_compare.py`: scores several runs on ONE manifest's val windows (validation only).
**COMPARISON on the same val set (v4 manifest, n=386; storage/training/val-compare-v3-v4.json):**
v3 val loss .517, TP165 FP54 TN151 FN16, P .753 R .912 F1 .825; v4 val loss .561, P .780 R .762 F1 .771.
**DECISION (fixed rule: lowest val loss)** — v3 stays the current accident candidate; v4 is NOT chosen and its
frozen tests were NOT scored (test counts unchanged: street 3, traffic 5). More same-recording highway windows
bought a little precision at a large recall cost — diversity of normal highway scenes, not count, is the limit.
Options for traffic precision (need Gowri's call): (a) new normal highway CCTV recordings (none on disk —
download needed); (b) choose a higher decision threshold on VALIDATION only (raising, never lowering; changes
the fixed 0.5 policy, so needs explicit approval); (c) accept and report as is.

**(20 Oct, night) DECISION** — Gowri: choose a higher decision threshold for v3 (run 20261020T143059165725Z) on
validation only, never below 0.5, then score both locked accident tests once with it.
**Rule fixed before looking at any threshold result:** validation set = val windows of
data/training/tad-accident-street-v4.json (n=386; superset of v3's own val, all from val recordings, no test
windows). Grid 0.50, 0.55, …, 0.95. Pick the threshold with the highest validation F1; ties → higher precision,
then lower threshold. Saved to <run>/threshold-selection.json; the checkpoint file is not modified. Test scoring
then uses that file (edge.eval_video --threshold-file) and writes test-<name>.thr<t>.json beside the 0.5 results.
This is a new candidate (v3 + threshold) and adds one score to each frozen test.
**WRITE + RUN** `edge/val_threshold.py` (rule above): v3 on v4 val (n=386): t=0.50 P .753 R .912 F1 .825 …
t=0.70 P .790 R .873 F1 .8294 (selected; 0.75 had F1 .8289) … t=0.95 P .844 R .685. Saved
`video_runs/20261020T143059165725Z/threshold-selection.json` (frozen_tests_read: false).
**WRITE** `edge/eval_video.py --threshold-file`: uses the selection only if it matches the checkpoint hash and is
>= 0.5; writes test-<name>.thr<t>.json; refuses to rescore an existing result file.
**RESULT — v3 @ 0.70, each frozen test scored ONCE:**
- Street accident test (n=134): TP26 FP3 TN96 FN9, **P .897 R .743 F1 .813** (at 0.50: P .857 R .857 F1 .857).
- Traffic-camera accident test (n=187): TP49 FP18 TN113 FN7, **P .731 R .875 F1 .797** (at 0.50: P .654 R .911 F1 .761).
- Test-score totals: street 4, traffic 6 (one per validation-chosen candidate). Neither test drove any choice.
- Status: below the 80% floor on both (street recall .743; traffic precision .731). Precision rose on both tests,
  recall fell — the threshold trades one for the other; it does not fix the traffic-camera false alarms.
**DECISION** — v3 @ 0.70 is the current accident candidate (threshold chosen on validation, per Gowri's
instruction); storage/model_status_extra.json updated; `edge/video_accident.py` now applies a matching
threshold-selection.json (>= 0.5) so the road check's offline option uses 0.70; captions updated.
Tests: new tests/test_val_threshold.py (3); pinned-candidate test now checks the selected threshold. **262 OK**.

**(20 Oct, night) DECISION** — Gowri: fight data from the accepted extra3 sheets (180 videos: 93 UCF Robbery,
78 SCVD Violence, 9 SCVD Normal; Codex dedup-screened, 320 withheld). Clear street fights → positives; calm street
clips → negatives; skip indoor/ambiguous. Retrain; choose epoch AND threshold on validation only, log both before
scoring; score the locked fight test once. Rules for the data (fixed now): pass 1 compact pages (scene + rough
fight times), pass 2 2-s window strips (each positive window confirmed by eye); all new clips train/val only,
split by source video (85/15, seed 154); SCVD is train/val only by policy.
**WRITE + RUN** `work/fight_extra3/pages.py` (pass-1 pages, sha verified, violent UCA caption times printed).
**REVIEW pass 1** (`work/fight_extra3/pass1.json`, pages work/fight_extra3/pages/00..29): 180 accepted extra3 videos →
**19 street-fight videos** (all SCVD Violence: street, sidewalk, car park, night pedestrian streets), **5 calm street**
(3 SCVD Normal, 2 UCF Robbery calm driveway/yard stretches), **156 skipped** (UCF Robbery almost entirely indoor shops;
SCVD indoor bars/shops/jails/stairwells; ambiguous framing, news overlays, bag-snatches that are not fights).
**WRITE + RUN** `work/fight_extra3/strips.py` — pass 2: 2 s candidate windows, 5-frame strips, each confirmed by eye.
**REVIEW pass 2** (`work/fight_extra3/pass2.json`, strips/00..14): 60 candidate windows → **41 fight** (17 street
recordings: brawls, punches, kicking a person on the ground, grappling), **13 no_fight** (calm street/yard/driveway),
**6 excluded** (aftermath only, figures too small, shoving not clearly violent).
**WRITE + RUN** `work/fight_extra3/build.py`: fresh fingerprint check of the 22 used videos against the 14 frozen
fight-test source videos → 0 links (none dropped); split by video 85/15 (seed 154). Added train 40 pos / 10 neg,
val 1 pos / 3 neg → `data/training/fight-street-v2.json` (train 269/775, val 60/112). Readiness OK.

**RULES FOR THIS FIGHT RETRAIN — fixed before training, epoch and threshold both on validation only:**
- Epoch: edge.train_video default rule — the epoch with the lowest validation loss (val = 172 windows of
  fight-street-v2.json). Same settings as before: R(2+1)D-18, freeze stem+layer1-2, lr 1e-3, batch 8, 25 epochs,
  patience 6, seed 154.
- Threshold: edge.val_threshold on the same validation set — grid 0.50..0.95 step 0.05, max validation F1; ties →
  higher precision, then lower threshold. Never below 0.50.
- Both values will be written here BEFORE the frozen fight test is scored once (eval_video --threshold-file).
- Frozen fight test so far: scored 2 times (20261019T064927035614Z, 20261020T090129666898Z). This will be the 3rd.
**RUN** — fight training on fight-street-v2 (log storage/training/fight-train-street-v2.log).
**CHOSEN ON VALIDATION (recorded before any test scoring):** run `video_runs/20261020T151516649338Z`
- **Epoch 4** (lowest val loss 0.4254; stopped at epoch 10). Val at 0.50 (n=172): TP51 FP10 TN102 FN9, P .836 R .850 F1 .843.
- **Threshold 0.60** (max val F1 .857: TP51 FP8 TN104 FN9, P .864 R .850); saved in the run's threshold-selection.json.
- Now scoring the frozen fight test ONCE with epoch 4 @ 0.60 (3rd score of this test).
**RESULT — frozen fight test, scored ONCE** (epoch 4 @ 0.60; `test-road-fight-test.thr0.60.json`, n=59, 14 groups):
**TP16 FP1 TN35 FN7 — P .941 R .696 F1 .800.** Misses: Assault005 ×6, Assault036 ×1; one false alarm (Normal_Videos075).
This test has now been scored **3 times** in total (20261019T064927035614Z @0.5: F1 .840; 20261020T090129666898Z @0.5:
F1 .930; 20261020T151516649338Z @0.60: F1 .800).
**Which fight model is current** — same fixed rule as for the accident models (lowest validation loss on one common
validation set; edge/val_compare.py on fight-street-v2 val, n=172; storage/training/val-compare-fight-v1-v2.json):
previous run 20261020T090129666898Z val loss .311 (P .870 R .783 F1 .825) vs new .425 (P .836 R .850 F1 .843) →
**previous model stays current**. Caveat, stated plainly: this comparison was run AFTER the new model's test score was
seen (for the accident v3/v4 pair it was run before); it uses validation only and the same rule, and its outcome
matches the pre-stated rule, but it was not pre-registered for this pair.
New run added to storage/model_status_extra.json as a non-current offline candidate (dashboard details table).
Read: the extra SCVD street fights helped validation recall but the frozen test lost recall on one long UCF
recording (Assault005); 41 windows from 17 short web clips are a small, different-looking addition.
Full suite 262 OK (storage/training/software-tests-20261020f.txt).

## 2026-10-21 — final wrap-up (no test scored, no retraining)

**DECISION** — Gowri: final wrap-up; do not score any test again; do not retrain with Codex's latest footage.
**READ** — Codex final status (CODEX_WORKLOG.md, DATA_APPENDIX.md, negatives2-summary.json): extra3 500 downloaded
(180 accepted / 320 withheld); street pedestrians 10 (5/5); negatives2 normal-traffic controls 16 downloaded,
10 accepted for review, 6 withheld (phase "partial-media-withheld"; not reviewed or used by Claude).
**CHECK** — every locked-test result on disk: fight test 3 scores, traffic-camera accident test 6, street accident test 4.
**RUN** — full suite **262 OK** (storage/training/software-tests-20261021.txt).
**WRITE** — dated backup `backups/20261021-claude-final/` (source.tgz incl. edge/shared/dashboard/tests/scripts,
review/build scripts, worklogs, model_status_extra.json; incidents.sqlite3; SHA256SUMS).
**WRITE + RUN** — dashboard: summary heading no longer says "scored once"; per-detector lines are wrapped text
(st.metric truncated values in narrow windows), showing F1, status, precision/recall, n, test name and role; Known
limits now state how many times each test was scored. test_model_status updated. Restarted via
`scripts\run_dashboard.ps1 -Restart` (the 15 Oct process replaced); verified in browser: 2 alerts awaiting review;
❌ Accident F1 79.7% Below 80% floor (P 73.1%, R 87.5%, traffic test); ⚠️ Fight F1 93.0% Below 90% target
(P 100%, R 87.0%); other checks not measured.
**WRITE + PUBLISH** — results page `docs/roadwatch-results.html` → https://claude.ai/artifact/SnirfbXpU7cQR8mHPy5pBn
(private): method, every frozen-test score with counts, test reuse counts, error patterns, data counts incl. Codex's,
limits. Wording note: fight does NOT meet the 90% target on all three metrics (recall 87.0%); the page says so.

## HANDOVER (final, 21 Oct 2026)
**Current offline candidates (live alarms still use the third-party accident.pt and fight ONNX):**
- Accident: run `20261020T143059165725Z` (v3), threshold 0.70 chosen on validation. Frozen tests: traffic
  P .731 R .875 F1 .797 (n=187; scored 6× in total); street P .897 R .743 F1 .813 (n=134; scored 4×). Below 80% floor.
- Fight: run `20261020T090129666898Z`, threshold 0.50. Frozen test P 1.000 R .870 F1 .930 (n=59; scored 3×).
  Above floor; below the 90% target on recall.
- Stampede/crowd index, mugging, falls, stopped vehicle, wrong-way, restricted zone: experimental / not measured.
**Rules still in force:** no training/tuning/selection on any frozen test; thresholds never below 0.50; one score per
candidate (eval_video refuses rescoring); choose epoch/threshold/candidate on validation, logged before scoring.
**Not done / options for whoever continues (each needs Gowri's go-ahead):**
1. Review Codex's negatives2 normal-traffic controls (10 accepted) as accident negatives → retrain → validation → one score.
2. Fight recall: RWF-2000 / NTU CCTV-Fights need Gowri's access requests; UCF Abuse not reviewed.
3. Live alarms: switching to the offline candidates and/or the vehicle-overlap gate for accident.pt is Gowri's decision.
4. Any new candidate adds to the test-reuse counts above; consider freezing a fresh test before further iterations.
**Key files:** docs/roadwatch-results.html; shared/model_status.py + storage/model_status_extra.json (dashboard
model list); edge/train_video.py, edge/eval_video.py, edge/val_threshold.py, edge/val_compare.py, edge/video_accident.py;
work/tad_accident/, work/new_footage/, work/fight_extra3/ (reviews and builders); backups/20261021-claude-final/.

## 2026-10-21 — experimental possible-weapon detector

**DECISION** — Gowri: train a small handgun/knife detector from data/external/weapon_* (read Codex's WEAPON_SOURCES note;
skip withheld), choose on validation only, label "possible weapon", add to dashboard as experimental, test on Codex's three
example videos; do not touch existing models.
**READ** — work/tad_review/source_research/WEAPON_SOURCES_20261021.md + Codex log: Dangerous Items all 4,000 withheld
(image rights); US Mock Attack 5,134 accepted / 15 withheld; Simuletic 139 accepted but class 1 merges gun+knife (synthetic);
SCVD Weaponized: 3 replay videos, no boxes; YOLO26n third-party checkpoint (not used).
**WRITE + RUN** `work/weapon/build_dataset.py` (rules in docstring): US Mock Attack accepted images only (re-hashed);
classes handgun, knife; images with any Short_rifle box dropped (658); split by camera — val = Cam1 (441 images:
158 handgun, 12 knife boxes, 320 empty), train = Cam5 + Cam7 (1,573 images: 1,215 handgun, 195 knife boxes, 825 empty after
keeping 1 in 4 empty frames). Output data/training/weapon_yolo/. No frozen test: only 3 cameras exist.
**RULES (fixed before training)** — `work/weapon/train.py`: init = copy of pinned COCO YOLOv8n (road_objects_yolov8n.pt read
only, sha checked); 40 epochs, imgsz 640, batch 16, seed 154, freeze 10, patience 15. Epoch = Ultralytics best.pt (max val
fitness on Cam1). Threshold = class-agnostic box F1 at IoU>=0.5 on Cam1 val, grid 0.20–0.90, max F1 (ties → higher).
Output artifacts/models/weapon/<UTC>/. Existing models untouched.
**WRITE (while training)** — `edge/weapon_detector.py` (PossibleWeaponDetector: loads latest artifacts/models/weapon run
only if best.pt matches report.json and threshold-selection.json; boxes labelled "possible weapon"; candidate after two
consecutive boxed samples). `edge/road_video_check.py`: option `weapon_enabled` (default False) → boxes drawn in preview,
per-sample `possible_weapon` score, report block `possible_weapon`; never passed to the alarm gate.
`dashboard/road_video_panel.py`: checkbox (off) + caption + chart line "Possible weapon (experimental)".
`shared/model_status.weapon_status` + summary expander "Experimental: possible weapon" (validation numbers, the three
example-video results with sheets) + Known-limits line. `work/weapon/check_videos.py` (qualitative run on Codex's three
SCVD Weaponized videos). Tests `tests/test_weapon_detector.py` (4) pass with a fake model.
Example videos (Codex sheets, viewed before scoring): w001 shop, person runs through carrying a long gun ~2–3 s; w002 shop,
person with a long gun at 0–0.5 s; w003 shop, person points a handgun at the cashier from ~6.3 s. Rifles are out of the
trained classes, so only w003 is in scope.
**RESULT — possible-weapon detector, run `artifacts/models/weapon/20261021T143734Z`** (log storage/training/weapon-train.log;
40 epochs, best.pt = epoch 32 by max validation fitness). Validation = held-out camera Cam1 (441 images, 320 with no weapon):
mAP50 .260 (handgun .482, knife .037 — only 12 knife boxes in val), mAP50-95 .120.
**Threshold chosen on validation: 0.30** (class-agnostic box F1, IoU>=0.5): TP65 FP18 FN105 boxes, P .783 R .382 F1 .514;
14 of 320 empty validation images got a box. (Grid in threshold-selection.json.) Below any usable bar — experimental only.
**Existing models untouched**: accident.pt, road_objects_yolov8n.pt, road_pose_yolov8n.pt sha256 identical before/after
(storage/training/models-sha-before-weapon.txt); the base was copied into the run folder before training.
**Example videos (Codex's three SCVD Weaponized, qualitative; work/weapon/check_videos.py; video-check.json, sheets,
video-check-key-frames.jpg; visual notes in video-review.json):**
- t_w001: boxes in 9/59 samples, candidates 2.8 s, 4.1 s — all on a fixed store display (false); the rifle carried is not detected.
- t_w002: boxes in 7/79, candidate 0.2 s — fixture at the frame edge (false); the rifle is not detected.
- t_w003: boxes in 33/77, candidates 0.9/1.3/4.0/5.2/6.5 s — the handgun is correctly boxed from ~6.1 s and while pointed at the
  cashier (6.4–7.5 s); false boxes on counter items ("knife" 4.3–5.3 s) and the register.
**Dashboard**: summary expander "Experimental: possible weapon" (validation numbers, the three video results, key-frame image),
road-video checkbox (off by default; boxes labelled "possible weapon"; never alarms), Known-limits line. Restarted on 8501 and
checked. Full suite **266 OK** (storage/training/software-tests-20261021b.txt).
**Limits**: one data source (staged university CCTV, 3 cameras, mostly indoor/entrance); validation is a single camera with 12
knife boxes; no frozen test; rifles/long guns excluded from classes; boxes do not establish who holds an object or intent.
Next levers (need Gowri's go-ahead): ordinary-object negatives (phones, tools — SOHAS once its licence conflict is resolved),
person/hand association, more cameras.

## 2026-10-21 — demo pack

**DECISION** — Gowri: DEMO_VIDEOS/ with one incident + one normal clip per anomaly, only where the replay alarms on the
incident and stays quiet on the normal; handgun clip as a flagged experimental extra; README with alarm times, clips to
avoid, OBS Virtual Camera steps. No test scored.
**RUN** — fresh 16-clip library replay (replay-20261021T155141Z, current code/models): only accident (incident alarm
1.28 s; normal quiet) and wrong-way (incident alarm 15.73 s; normal quiet) qualify. Fight missed (0.79 < 0.80), fall pair
both raise accident false alarms, stopped vehicle missed, crowd/restricted zone/mugging no alarms → excluded, listed.
**WRITE** — DEMO_VIDEOS/: accident/ (accident-gallery-05.mp4, traffic-review-01.mp4), wrong_way/ (ota-roundabout-
wrong-way-01.mp4 + its timestamps sidecar, traffic-review-02.mp4), EXPERIMENTAL_possible_weapon/ (SCVD t_w003 original)
— byte-for-byte copies of originals (no re-encode; sha256 = library source fingerprints).
**RUN** `work/demo/verify_demo.py` → DEMO_VIDEOS/verification.json: each demo file replayed in full through the unchanged
road check: accident incident 1.28 s, accident normal (full 21.5 s) quiet, wrong-way incident 15.73 s, wrong-way normal
(full 42.5 s) quiet; weapon clip: no alarms (option never alarms), possible-weapon candidates at 1.2 / 4.2 (false) / 6.9 s.
**WRITE** DEMO_VIDEOS/README.md (table, do-not-use list, dashboard steps, OBS Virtual Camera steps with the wrong-way lane
settings from traffic_rules_manifest; notes the live path is untested with these clips and times may differ).
**NOTE (21 Oct, ~21:50)** — the dashboard process Claude restarted at ~20:41 later exited with ImportError
(`test_reuse_counts` / `render_summary_details`) while Codex was mid-edit; CODEX_WORKLOG.md records that Gowri transferred
dashboard ownership to Codex today (backup backups/codex-dashboard-20261021T160918Z). The names now exist in Codex's files and
port 8501 answers 200. Claude made no further dashboard edits and did not restart it; dashboard is Codex-owned from here.

## 2026-10-21 (late) — dashboard task continued (after Codex takeover)

**DECISION** — Gowri: continue the dashboard task Codex started (friendly front screen; details on demand; Demo mode
for DEMO_VIDEOS). No retraining, re-scoring, threshold or model changes; run full tests and protected-file check.
**READ** — CODEX_WORKLOG "Codex dashboard takeover": backup backups/codex-dashboard-20261021T160918Z + 220 protected
fingerprints (protected-before.json). Codex had in fact also edited (21:42–21:45, unlogged): command_center.py (front
summary + tabs Live monitor / Alerts / Demo mode / Details with sub-tabs), summary_panel.py (render_summary_details,
test-reuse expander), model_status.test_reuse_counts, styles.css, and NEW dashboard/demo_panel.py, dashboard/alert_panel.py,
shared/demo_catalog.py, shared/dashboard_evidence.py. No edits after 21:45 → Codex idle; built on its code, did not revert.
**CHECK** — protected fingerprints before my edits: 220 checked, 0 changed, 0 missing (`work/demo/check_protected.py`).
**WRITE**
- Front screen (`summary_panel.render_summary`, new `live_sources`): three columns — Live source (cameras configured,
  running/stopped, webcam index or "network stream"; stream URLs never shown), Current alerts (count + up to 3 with
  camera and time), Model status (accident/fight candidate F1 with precision/recall and status; weapon flagged
  experimental; other checks not measured). command_center passes the camera hub. "Incident queue" wording → "Alerts".
- **Wrong-way demo timing fix**: replay reports the alarm at 15.73 s on the original camera clock, but the 10 fps demo
  file shows it at frame 135 = **13.5 s on the player**. `shared/demo_catalog.capture_clock/playback_seconds` derive the
  player time from the clip's timestamps sidecar (nearest frame); expected-alarm labels and Demo-mode charts use player
  time and show the camera-clock time in brackets. verification.json (protected) unchanged. DEMO_VIDEOS/README.md
  corrected (13.5 s on the player), tab names updated, Demo mode added as Option A.
- Demo mode chart: model scores + rule indices (wrong-way index rising to 100) on the video timeline; note when the saved
  trace covers only the library excerpt (normals: first 20 s; full clips verified quiet in verification.json).
- Tests: NEW tests/test_dashboard_demo.py (8): pack fingerprints and player times (1.3 s, 13.5 s); changed/escaping clips
  refused; saved traces need matching source + model versions; rule alerts get no invented trace; live sources hide
  URLs; test-reuse counts = fight 3 / traffic 6 / street 4; front screen + details expanders render; Demo mode renders
  for incident, wrong-way and experimental clips without importing any detector module.
**RUN** — full suite **274 OK** (storage/training/software-tests-20261021c.txt). Protected fingerprints after: 220 checked,
0 changed, 0 missing (storage/training/protected-check-20261021.txt). Dashboard restarted on 8501 and checked in the browser:
front screen (No camera connected · 2 alerts awaiting review · Accident ❌ F1 79.7% · Fight ⚠️ F1 93.0% · weapon experimental),
Demo mode plays the accident clip with "1.3 s on the video", no console errors. (A stray click hit "Refresh records" during
the check; it only reloads the page.)
No training, scoring, threshold or model changes.

## 2026-10-22 — reconciliation with Codex's "Dashboard takeover finished and verified"

**READ** — CODEX_WORKLOG 22 Oct entry: says it retained Claude's refinements (live-source summary, capture-clock mapping,
rule-index charts, 8 dashboard/demo tests), ran 274 tests and the 220-file protected check; added only verification output
under work/dashboard-takeover/ (completion.json, logs, screenshot) and the AVI browser preview in storage/dashboard_demo_previews/.
**COMPARED** — no file in dashboard/, shared/, tests/, DEMO_VIDEOS/ or edge/ is newer than Claude's last log entry
(21 Oct 23:20); newest source file is 21 Oct 23:15:45 (Claude's test edit). completion.json "changed_sources" is relative to
Codex's 21 Oct backup, so it includes Claude's work, not new Codex edits. Key pieces present: live_sources/front columns,
playback_seconds + capture_clock (nearest frame), rule-index chart, test_reuse_counts, "Experimental: possible weapon",
README 13.5 s. **Nothing to restore; nothing overwritten.**
**RUN** — full suite **274 OK** (storage/training/software-tests-20261022.txt); protected fingerprints **220 checked,
0 changed, 0 missing** (storage/training/protected-check-20261022.txt).
**NO RETRAIN/RESCORE/RETHRESHOLD** — no files under artifacts/models, data/evaluation, data/training or
storage/model_status_extra.json newer than 21 Oct 23:20; still 13 frozen-test score files; thresholds unchanged
(accident v3 0.70, fight SCVD run 0.60, weapon 0.30).
**RESTART + BROWSER** — dashboard restarted on 8501 (scripts\run_dashboard.ps1 -Restart). Front screen: No camera connected ·
2 alerts awaiting review · Accident ❌ F1 79.7% (P 73.1%, R 87.5%) · Fight ⚠️ F1 93.0% (P 100%, R 87.0%) · weapon
experimental. Demo mode: wrong-way clip shows "13.5 s on the video · wrong way candidate (camera clock 15.73 s)"; accident clip
video element fully loaded (5.96 s, no error) after a fresh page load. Earlier console errors in the tab came from the overnight
sleep/old server (ERR_NETWORK_IO_SUSPENDED), not from this restart.
**STATUS: dashboard final.**

## 2026-10-22 — audible alert + red banner, real-time score charts (dashboard panels only)

**ASKED** — beep/siren with red banner, Sound on/off toggle and Test sound in the live and road-video check views and in
Demo mode at the expected alarm time; real-time 30 s line chart (scores, dashed thresholds, alarm markers, "Show chart"
toggle) on the front screen and in Demo mode, synced to the video. Edit only dashboard panels; do not touch edge/rules_*.py
(Codex editing), any model, threshold or frozen test.
**BACKUP** — originals of every edited panel in backups/claude-sound-chart-20261022/.
**CHANGED (dashboard/ only)**
- alarm_component/index.html (shared by live camera, road-video, anomaly-video and zone checks): red banner (role=alert)
  naming the alarm category and source with local time; it appears for every new alert even when sound is off or blocked;
  "Silence alarm" clears it. "Enable alarm sound"/"Mute" became a 🔊 Sound on / 🔇 Sound off pair (aria-pressed);
  Test sound unchanged. Element ids and siren behaviour kept, so tests/test_alarm.cjs passes unchanged.
- Captions in road_video_panel, anomaly_video_panel, live_zone_panel, progress_panel: "Enable alarm sound" → "Sound on".
- NEW demo_player.py + demo_player_component/ (index.html, logic.js): Demo mode player = HTML5 video (served by Streamlit's
  media manager, like st.video) + canvas chart of the saved replay scores revealed up to the playhead over a scrolling 30 s
  window, dashed unchanged thresholds (accident 0.60, fight 0.80, possible weapon 0.30 flag-only, rule index 100 drawn as
  1.0), alarm marker; a 3 s two-tone siren + red banner when playback crosses the expected alarm time on the PLAYER clock
  (accident 1.28 s, wrong-way 13.5 s, not camera clock 15.73 s); seeking back re-arms; a seek jump over it does not fire.
  Experimental weapon clip: grey "flag (no alarm)" markers at 1.2/4.2/6.9 s, never beeps. Sound on/off, Test sound and
  Show chart controls inside the player. Still no detector runs and no alert record is created.
- FOUND + FIXED: wrong_way_INCIDENT_roundabout.mp4 is MPEG-4 Part 2 (FourCC FMP4); browsers refuse it (MediaError 4), so
  this clip never played in Demo mode before (old st.video too). demo_player.browser_copy makes an H.264 viewing copy in
  storage/dashboard_demo_previews/<sha>.mp4 + receipt (same scheme as the AVI preview); same frame count and fps, original
  unchanged and still sha-verified.
- demo_panel.py uses the new player; the full saved-trace expander is kept ("Full saved score trace and alarm timing").
- NEW live_chart_panel.py, called from command_center.py under the front-screen summary: "Show chart" toggle (on by default)
  + st.fragment(run_every=1) Altair chart per running camera from the worker's existing history: last 30 s of accident and
  fight scores and non-zero rule indices ÷100, dashed thresholds, red markers for alerts that fired. No camera → caption only.
  Note: reading snapshots counts as viewing, so a running camera is kept alive while the front screen is open.
**NOT CHANGED** — shared/, edge/ (incl. Codex's rules_*.py), models, thresholds, frozen tests, DEMO_VIDEOS (README still says
"no alarm sounds in this mode" — now outdated; not edited because it is outside dashboard/). New DEMO_VIDEOS folders
(OWN_MODEL_fight, RULES_*) appeared from Codex; Demo mode lists only clips in the protected verification.json.
**TESTS ADDED** — tests/test_dashboard_alerts.py (8: player-clock alarm times, quiet clips, weapon never alarms, thresholds +
rule scaling + coverage note, FMP4→H.264 copy with same frames, banner/sound controls, live 30 s data + chart layers,
front-screen toggle) and tests/test_demo_player.cjs (crossing, re-arm, scrolling window, playhead reveal), which the Python
test also runs together with test_alarm.cjs.
**RUN** — full suite **292 OK** (274 earlier + 8 mine + 10 from Codex's new test_rules_*.py)
(storage/training/software-tests-20261022c.txt). One earlier run had 2 AppTest 10 s timeouts while the laptop slept
(clock jumped 10:40→14:18; kept as software-tests-20261022b-slept.txt); both pass alone in ~4 s and in the clean rerun.
Protected fingerprints **220 checked, 0 changed, 0 missing** (protected-check-20261022c.txt).
**RESTART + BROWSER** — dashboard restarted on 8501. Front screen shows "Show chart" + "no camera is running" caption.
Demo mode, wrong-way incident: H.264 copy loads (18.8 s, no media error); seeking 13.3 → 13.55 s showed the red banner
"ALARM at 13.5 s: wrong way candidate"; chart shows the wrong-way index reaching the dashed 1.0 line at the red marker.
Not verified: actual audio output (no speakers in this check; Test sound needs a real click), and the live chart with a real
camera (none connected).
No training, scoring, threshold or model changes.

## 2026-10-22 — Codex's own-model and rule demo pairs wired into Demo mode

**READ** — work/demo_rules/HANDOVER.md; edge/rules_status.py (demo_rule_status) and edge/rules_runner.py (run_case,
playback_alerts) — imported only, not edited. Manifest DEMO_VIDEOS/RULES_DEMOS.json (kept separate from protected
verification.json). run_case reads hash-verified saved traces (~0 ms); recompute is never called from the dashboard.
**BACKUP** — backups/claude-rule-demos-20261022/ (demo_panel.py, demo_player.py, demo_player_component/, README.md).
**CHANGED**
- dashboard/demo_panel.py: clip list = accident, wrong-way, then OWN_MODEL_fight, RULES_restricted_zone, RULES_fall,
  RULES_crowd_risk (incident + normal each), experimental weapon last; same selectbox key/values as before. New pairs
  play through the same player (banner, siren, 30 s chart on the player clock); expected-alarm box, duration,
  "recorded demo, not live inference", exact status label, Codex's limits note, full trace expander. A tampered or missing
  input shows "This demo is unavailable (not quiet)". Status table "What each anomaly can do today": Accident, Wrong-way,
  Fight (own model) = Demo ready; Restricted zone, Fall, Crowd surge = Rule-based (demo-tuned, not measured);
  Stopped vehicle, Mugging, Stampede (crowd-surge proxy only) = Not working; Possible weapon = Experimental, never alarms.
  Statuses for the new kinds come from demo_rule_status(); a failed pair is always Not working.
- dashboard/demo_player.py: rule_payload() — fight score (threshold 0.50, two in a row) and rule index ÷100 (dashed at
  100) labelled separately, None gaps kept, alarms = playback_alerts() rows with stable IDs (not index==100).
- demo_player_component/index.html: siren now latches until "Silence alarm" (was 3 s), alarms deduplicated by stable ID
  per playback session, cleared on clip switch; only an explicit seek back before an alarm re-arms it; Sound on resumes a
  pending latched alarm. Banner says "recorded demo, not live inference".
- DEMO_VIDEOS/README.md: Option A line ("no alarm sounds in this mode") now describes Sound on / Test sound / banner /
  latched siren / chart; the "Dashboard wiring is pending with Claude" paragraph now says the pairs are in Demo mode.
**NOT CHANGED** — models, thresholds, existing tests, edge/ (incl. rules_*.py), shared/, verification.json, RULES_DEMOS.json.
**TESTS ADDED** — tests/test_dashboard_rule_demos.py (6): four pairs listed; alarm times/IDs (fight 12.5, fall 17.2,
crowd 4.2, zone 29.8 + 6 more), normals quiet; score vs index labels/thresholds and None gaps; status table per anomaly;
failed pair never shown ready; AppTest selecting each new clip with no rules_fight/rules_extract/torch/ultralytics import.
**RUN** — full suite **304 OK** (298 + 6) (storage/training/software-tests-20261022d.txt); test_alarm.cjs and
test_demo_player.cjs PASS; protected fingerprints **220 checked, 0 changed, 0 missing** (protected-check-20261022d.txt).
**RESTART + BROWSER** — dashboard restarted on 8501. Demo mode → Fall (rule) · incident: video loads (31 s, no media error);
seek 17.0 → 17.3 s shows "ALARM at 17.2 s: Fall — recorded demo candidate"; still latched at 17.6 s; Silence alarm clears
it and playing on to 18 s does not re-fire. Chart shows the fall index reaching the dashed 100 line at the marker.
Not verified: audible output (needs a real click and speakers).
No training, scoring, threshold or model changes.

## 2026-10-22 — detected-only charts, ANOMALY DETECTED banner, "Upload a video as live camera"

**ASKED** — (1) Demo mode and live chart: no expected-alarm text/markers; chart = scores + red marker where an alarm is
actually detected on playback. (2) Big red "ANOMALY DETECTED: <type>" banner next to the video/camera view while an alarm
is active, cleared when it ends. (3) Live monitor "Upload a video as live camera" through the real live detectors with the
same banner/chart, plus Codex's rule detectors and own fight model as labelled options (HANDOVER.md). No model, threshold
or test changes.
**BACKUP** — backups/claude-upload-banner-20261022/ (whole dashboard/ + the 4 test files edited below).
**CHANGED (dashboard/)**
- demo_player_component (index.html, logic.js): no threshold lines, no faint "expected" marker; red alarm markers and grey
  weapon flags drawn only once playback reaches them. Big banner "🚨 ANOMALY DETECTED: <type>" directly above the video,
  active from the detection until 5 s after the last one (logic.js active()), then cleared; seeking back before it clears it.
  Siren still latches until the "Silence alarm" button (shown only while latched).
- demo_panel.py: removed "Expected alarm time" boxes, saved flag times, "stayed quiet" notes, the full-trace expanders
  (they showed scores ahead of playback) and the alarm-time columns (status table now says "Demo pair": incident alarms,
  normal quiet / failed / incident missed; verification table without expected times).
  demo_player.py: alarms carry a display type; rule clips also get the frame-preserving H.264 viewing copy when needed.
- NEW anomaly_banner.py: banner + active_anomalies (5 s hold) used in Live monitor (beside each camera image), road-video
  and anomaly-video checks (video clock).
- live_chart_panel.py: thresholds removed; scores + red detected-alarm markers; extra series for uploaded-video detectors.
  camera_panel.py: per-camera chart replaced by this chart (old 60 s chart with constant threshold lines removed);
  "Upload a video as live camera" expander; Start routes uploaded sources; "Video finished" note.
- NEW uploaded_video.py: save_upload (local, fingerprint-named, must decode) → UploadedVideoWorker (CameraWorker subclass,
  same LiveModels, recorders, alert gate, scene/traffic rules) fed by PacedVideoCapture (real-time pace; when inference
  lags, frames are still decoded and given to the own fight model, which needs every frame). Optional extras, off by
  default: Restricted zone (virtual polygon) / Fall / Crowd surge — "rule-based, demo-tuned, not measured" (DemoRules,
  new engine per start, Farneback camera motion as in the extractor, pose keypoints enabled for Fall) and "Fight, own
  trained model — trained video model, demo replay; not remeasured" (FightDemoScorer, Codex's label from the handover).
  Their alarms go into the worker's alert list (siren, banner, chart) but NOT into the Alerts queue (SceneEventRecorder
  does not accept these kinds). Stopped vehicle and mugging are not offered (no qualifying pair).
- summary_panel.live_sources: uploaded source shown as "uploaded video".
**FOUND** — Codex replaced the crowd pair at about 14:19 and RULES_DEMOS.json at 15:29 (MOT20-04/MOT17-04; alarms now
11.6 s and 36.0 s; files are MPEG-4 Part 2, which browsers cannot play) → H.264 viewing copy added for rule clips.
**TESTS** — NEW tests/test_dashboard_upload.py (11) and tests/test_anomaly_banner.cjs. EDITED my own dashboard tests where
they pinned what was removed on request: test_dashboard_demo.py (2 asserts: expected-alarm info → now asserted absent),
test_dashboard_rule_demos.py (status column; info texts → asserted absent; crowd times read from Codex's manifest),
test_dashboard_alerts.py (live chart: no threshold data/layers), test_demo_player.cjs ('setLineDash' → 'ANOMALY DETECTED').
**REAL-MODEL SMOKE (no recorders, nothing saved)** — scratchpad smoke_upload.py: old 16 s crowd clip ran in 16.5 s wall at
3 samples/s; own fight model alarmed at 3.0 s; crowd rule peaked at index 44, no alarm (live samples ~3 fps at conf 0.25,
the recorded demo used 5 fps at conf 0.10). Fall clip (31 s, fall + zone): zone alarms from 16.5 s, accident model false
alarms from 17.5 s (known, README), fall rule index never available (rule was tuned with 1280 px pose; live pose
unchanged). Demo-tuned rules do not transfer unchanged to the live sampling; not tuned here.
**RUN** — full suite **315 OK** (storage/training/software-tests-20261022f.txt); 4 Node tests PASS; protected fingerprints
**220 checked, 0 changed, 0 missing** (protected-check-20261022f.txt).
**RESTART + BROWSER** — 8501 restarted. Live monitor shows "Upload a video as live camera" with labelled options (file
upload itself not driven from the browser tool). Demo mode → Crowd surge (rule) · incident: H.264 copy plays (83.2 s);
no banner at 11.4 s; "ANOMALY DETECTED: Crowd surge" at 11.7 s with Silence alarm shown; banner cleared at 17.0 s; chart
shows only the index line and the red "ALARM 11.6 s" marker.
Not verified: audible output; a real browser upload end to end.
No training, scoring, threshold or model changes.

## 2026-10-22 — private GitHub repo preparation (local only, nothing pushed)

**git init** (branch main). The folder is owned by the CodexSandboxOnline Windows user, so git reports "dubious
ownership"; every command used `git -c safe.directory=<this folder>` — global git config NOT changed.
**.gitignore** (old one kept in backups/gitignore-before-git-init-20261022.txt): requested exclusions (data/external/,
data/training/videos/, storage/, artifacts/ except artifacts/MODELS.md, backups/, work/**/review*, work/**/sheets/,
test-temp/, *.db, *.sqlite3, .env, credential/stream files) plus, beyond the request: all video/audio and model-weight
types; dataset frames/archives/YOLO labels under data/; images, dataset inventories/fingerprints and observation caches
under work/ (tad_review/, dataset_research_*/, dataset_acquisition_*/, road-source-probe/, demo_rules/observations/);
DEMO_VIDEOS clips (manifests kept); third_party/ snapshots (README + source-manifest kept); docs/upstream-readme.md;
environments/caches. Without these the commit would have been 2.75 GB / 13,099 files with a 109 MB file.
**artifacts/MODELS.md**: 33 weight files with size, role and SHA-256 (hashes computed today).
**Secret/personal-data scan** (all 705 committed files; values never printed): no keys, tokens, passwords, private keys
or seed phrases. Credential-style URLs only in test fixtures (rtsp://user:secret@cam, example.test, a rejected-URL
list in blockchain tests). Absolute paths with the owner's Windows user name in ~75 logs/docs. 3 upstream Gmail
addresses in docs/upstream-readme.md → excluded. Excluded third_party/: Twilio/Mongo/Supabase values are placeholders;
one phone-format number in road-sms-alerts/app.py:65.
**Docs**: new README.md (old change-log README moved to docs/project-history.md), DATA_SOURCES.md (Codex's
work/tad_review/DATA_APPENDIX.md copied unchanged + header + "Updates after the snapshot"), requirements.txt (pinned
from the working environment).
**First commit** (local, main): 705 files, 31.6 MB working size; .git ≈ 6 MB. No remote added, nothing pushed.

## 2026-10-22 — GitHub remote checked (private repo GG20112004/RoadWatch)

Gowri created the private repo and had already added `origin` (lowercase URL) and pushed `main`. Claude set the URL to
the exact name https://github.com/GG20112004/RoadWatch.git (case only), confirmed `git ls-remote` main =
2150ee2629d7392e21fcd454a6eafc949da1e0a5 = local HEAD, and an anonymous GitHub API request returns 404 (not public).
Claude pushed nothing. This entry is a local, uncommitted change.

## 2026-10-23 — share bundle for teammates (fresh clone showed "Demo pack unavailable")

**Cause** — git excludes clips, weights and local stores, so a clone has no demo pack. .gitignore NOT changed; nothing pushed.
**Bundle** — outside the repo in `../RoadWatch_share/` (paths relative to the project root, unzip straight into it):
- `RoadWatch_DEMO_VIDEOS.zip` — whole DEMO_VIDEOS (13 clips, wrong-way timestamps sidecar, manifests, README), 141 MB.
- `RoadWatch_models.zip` — `artifacts/` (all weights incl. fight/temporal_classifier.onnx.data, MODELS.md, comparison
  dependencies), `tools/video-runtime/` (FFmpeg), `storage/dashboard_demo_previews/` (H.264 browser copies + receipts),
  `storage/integration/road-video-check/` (saved accident/wrong-way score traces), `storage/model_status_extra.json`,
  `storage/evidence/{accident,fight}_smoke.json`, and exact LF copies of `edge/rules_demo.py` + `edge/rules_fight.py`, 1,966 MB.
- `SETUP_FOR_TEAMMATE.md`.
Rule-demo traces (work/demo_rules/pack_traces, clip_refresh/pack_traces) are already in git.
**Found** — on Windows (core.autocrlf=true) a clone checks out edge/rules_demo.py and rules_fight.py with CRLF, so their
SHA-256 no longer matches RULES_DEMOS.json's pinned hashes and all 8 Codex demo clips would be "unavailable". The bundle
ships the exact files; the lasting fix is a `.gitattributes` (`edge/rules_*.py -text`) commit — not done, needs go-ahead.
**Clean-copy test** — `git clone` of the local repo to a temp folder + both zips extracted: demo_readiness core models
present; 5/5 verified clips + 8/8 rule clips load, all browser-playable H.264 (existing previews, no FFmpeg run), saved
traces load (alarm times match), model status/test-reuse/weapon load, AppTest Demo mode renders all 13 clips with no
error/exception. Only the optional teammate human branch is missing (third_party/teammate-hads models + .venv-hads),
deliberately not bundled. Temp clone deleted.
**Follow-up (Gowri: "finish it off")** — added `.gitattributes` (`edge/rules_*.py`, `DEMO_VIDEOS/*.json`,
`work/demo_rules/**/*.json` as `-text`), renormalised those JSON files to their exact on-disk bytes (no content change
beyond line endings), committed locally as 1089df8 — NOT pushed. A fresh clone now matches all 14 hash-pinned files
byte-for-byte, so the bundled LF copies are only a fallback. SETUP_FOR_TEAMMATE.md now says to `git pull` first.

## 2026-10-23 — LIVE_UPLOAD_CLIPS, live-upload reality check, clean-copy dashboard test

**Clips** — `../RoadWatch_share/LIVE_UPLOAD_CLIPS/`: 13 flat H.264/yuv420p MP4s (01_accident … 07_possible_weapon) +
README.txt. Converted with bundled FFmpeg (libx264, yuv420p, +faststart, passthrough timing): wrong-way incident and both
crowd clips (MPEG-4 Part 2) and the weapon AVI; the rest copied byte-for-byte. Frame counts/fps identical to originals.
Zipped as RoadWatch_LIVE_UPLOAD_CLIPS.zip (130.5 MB).
**Live upload** — each INCIDENT clip run through the dashboard's upload code path (UploadedVideoWorker + LiveModels +
matching opt-in detector; wrong-way lane/direction from DEMO_VIDEOS/README.md), real time, recorders off (nothing saved).
The browser file picker itself was not driven. Results (Demo mode time → live):
- fight (own model) 12.5 → alarm 12.8 s. restricted zone 29.8 → alarms from 30.9 s.
- crowd surge 11.6/36.0 → only one alarm at 77.5 s (late).
- accident 1.3 → 1 of 3 warm runs (1.5 s); peaks 0.579/0.715/0.645 around the unchanged 0.60×2 rule. First cold run lost
  the whole 6 s clip to model warm-up.
- wrong-way 13.5 → 1 of 4 runs (14.0 s); index peaks 54/100/40/54.
- fall 17.2 → no fall alarm; false "Suspected accident" from 11.4 s. weapon → no alarm (not in live path, by design).
Nothing tuned or changed.
**Clean-copy test** — git clone (incl. .gitattributes commit) + both zips extracted per SETUP_FOR_TEAMMATE.md; `git status`
clean; dashboard started from the clone on port 8502; in the browser all 13 Demo mode clips loaded (no "unavailable",
video readyState 4, no media error); every incident showed "ANOMALY DETECTED: <type>" only after its alarm time with
Silence alarm shown; every normal clip and the weapon clip never showed a banner when stepped through; chart red-marker
pixels 0 before / 2,219 after the accident alarm. Nothing missing → zips unchanged. Siren audio not heard (no speakers
in this check). Port-8502 dashboard stopped, temp clone deleted; main dashboard on 8501 still up.
**Sizes** — RoadWatch_DEMO_VIDEOS.zip 140.8 MB, RoadWatch_models.zip 1,966.4 MB, RoadWatch_LIVE_UPLOAD_CLIPS.zip 130.5 MB.
Not pushed; .gitignore unchanged.

## 2026-10-23 — removed the "What each anomaly can do today" table from Demo mode

**Removed** — dashboard/demo_panel.py: the table heading, st.dataframe, caption, the `anomaly_status()` helper, the
DEMO_READY/RULE_BASED/NOT_WORKING constants, and the "See the status table below" caption. Kept: clip player, alarms,
banner, siren, chart, per-clip notes; `demo_rule_status()` (Codex's edge/rules_status.py, untouched) still supplies each
rule clip's limits note. Front-screen model status and Details tab untouched.
**Tests** — tests/test_dashboard_rule_demos.py: removed StatusTableTests (2 tests that asserted on the table); the Demo
mode AppTest now asserts the table heading is absent instead of a dataframe being present.
**Docs** — README.md and DEMO_VIDEOS/README.md no longer mention the table.
**Run** — full suite **313 OK** (315 − 2 removed; storage/training/software-tests-20261023a.txt); protected fingerprints
220 checked, 0 changed, 0 missing. Dashboard restarted on 8501; in the browser all 13 Demo mode clips load (no
"unavailable", no table), every incident shows its ANOMALY DETECTED banner at the alarm time, normals and the weapon clip
stay quiet. Not committed, not pushed.

## 2026-10-23 — street CCTV "handgun" clip for the 24 Oct demo (no training, no dataset search)

**Clip** — Gowri's message named no file; used Codex's only pending weapon candidate: Wikimedia Commons Karachi eatery
robbery, work/demo_rules/clip_refresh/weapon_candidates/karachi_street_cctv.webm (already downloaded 22 Oct; SHA-256
3021be5d… and 12,336,174 bytes match Codex's receipt; 100.1 s, 1280×720, 30 fps VP9). No new download.
**Visual review** (work/weapon/karachi/review-*.jpg) — robber in a shawl takes phones/wallets from the seated group 34–42 s;
a second man (grey jacket, white cap) carries a LONG GUN at ~32.5–33.5 s. No handgun is visible at this resolution.
The detector's classes are handgun/knife only; long guns are out of scope.
**Actual inference** (work/weapon/karachi/run_inference.py → inference.json) — unchanged weights (hash-checked), conf 0.30,
imgsz 640, 10 samples/s, existing rule (candidate = boxes in 2 consecutive samples). Boxes in 238/1,001 samples; 44
candidates from 1.3 s to 83.0 s, peak 0.64. Box review (boxes-review.jpg): 32.0–32.1 s (0.44/0.32) on the long-gun
carrier's hands → candidate 32.1 s; the others checked (1.3, 4.2, 7.2, 14.0, 33.4–33.6 bag, 41.1 phone, 45.2, 57.4 s) are
false boxes on phones/hands/bags/jug; 10 candidates fire before any weapon appears. Verdict: detection FAILS as a usable demo.
**Demo (dashboard)** — new dashboard/weapon_demo.py + two Demo mode entries (demo_panel.py):
(1) "Possible weapon (experimental) · street CCTV robbery, actual detector output": H.264 copy with the actual boxes burned in
(work/weapon/karachi/make_annotated.py → storage/dashboard_demo_previews/karachi-weapon-boxes.mp4 + receipt), score chart,
grey "possible weapon, experimental" flags at the 44 candidates as playback reaches them; NO banner, NO sound (policy
unchanged; live-camera policy untouched). (2) "SIMULATED ALARM TEST · not a detection": orange label, manual "Trigger
simulated alarm" button → banner "🧪 SIMULATED ALARM TEST — not a detection" + siren until Silence alarm; over the normal
accident-traffic clip; never worded as a detection. Player (index.html): simulated mode, configurable flag label, red-marker
legend only when a clip has alarms. Demo-only weapon sound NOT implemented — needs Gowri's decision.
**Tests** — NEW tests/test_weapon_demo.py (7). Full suite **320 OK** (software-tests-20261023c.txt); Node tests pass;
protected fingerprints 220/0/0. Browser (8501, restarted): weapon entry plays 100.1 s, no banner/siren at any time, flags
appear only once reached; simulated entry: label + button visible, no banner without click, banner + Silence after click,
cleared by Silence. Audio not heard.
**Share** — ../RoadWatch_share/RoadWatch_weapon_demo_addon.zip (boxed video + receipt + inference.json, 23.7 MB);
SETUP_FOR_TEAMMATE.md updated. Nothing committed or pushed.
**Follow-up — demo-only weapon siren (Gowri approved: "add the demo-only siren on weapon flags in Demo mode only, clearly
labelled experimental; leave the live-camera policy unchanged")** — dashboard/weapon_demo.py: each of the 44 recorded flags
becomes a Demo-mode alarm (stable id, no extra red marker; the grey flag is the marker) with an ORANGE banner
"⚠️ POSSIBLE WEAPON — EXPERIMENTAL, unverified" + note "not a verified detection · most flags on this clip are false";
siren latches until Silence alarm, re-latches at the next flag. index.html: optional bannerPrefix/bannerNote (default
wording unchanged for other clips), alarms with marker:false not drawn as red markers. Live camera, road-video, uploaded
video, edge/ and shared/: no diff. tests/test_weapon_demo.py updated (demo-only alarms + live path still never alarms on
weapon boxes). Full suite **321 OK** (software-tests-20261023d.txt); Node tests pass; protected 220/0/0. Browser: banner
absent at 1.0 s, orange banner + Silence at 1.3 s, cleared after Silence, re-latched at 32.1 s, no "ANOMALY DETECTED".
Backups of pre-siren files in backups/claude-weapon-demo-20261023/. Add-on zip unchanged (code only). Not committed/pushed.

## 2026-10-23 — DEMO_VIDEOS experimental shop-robbery clip: alarm before the first box (one clip only)

**Investigation** (Demo mode, browser): this clip's payload came from `demo_payload()` with `alarms: []`; its grey chart
flags were FIXED times (1.2/4.2/6.9 s) copied from DEMO_VIDEOS/verification.json `possible_weapon_candidates_seconds`
(an earlier replay with a different sampling phase), and its browser copy showed NO boxes at all — so the flag fired with
nothing on screen. Not reproduced: no banner/siren on page load, and a latch from the street-CCTV entry does not carry over
(reset on clip switch). No alarm for this clip existed anywhere before; the only weapon siren was the street-CCTV entry
(dashboard/weapon_demo.py, approved 23 Oct for weapon flags in Demo mode only). Live paths never alarm on weapon boxes.
**Fix (generic, no filename or time hard-coded)** — NEW work/weapon/demo_trace.py records the unchanged detector (hash-checked
weights, conf 0.30, imgsz 640, 10 samples/s, existing 2-in-a-row rule) for a clip, keyed by its SHA-256:
work/weapon/demo_traces/<sha>.json + storage/dashboard_demo_previews/<sha>-weapon-boxes.mp4 (+ receipt); unconfirmed boxes
thin yellow, confirmed thick red. dashboard/demo_player.py: `weapon_trace()` (receipt-verified lookup by sha) and
`weapon_trace_payload()`; for an experimental-role clip with a trace, Demo mode plays the boxed copy and fires
alarm + orange "⚠️ POSSIBLE WEAPON — EXPERIMENTAL, unverified" banner + red chart marker at each recorded candidate (first
confirmed box of an episode); siren latched until Silence alarm; verification.json flags no longer used for it.
`demo_payload()` unchanged. demo_panel.py: notes text for experimental clips.
**Actual detections** (trace eaa2fb25…): first box 0.8 s (unconfirmed), first confirmed 0.9 s; candidates 0.9, 1.3, 4.0, 5.2,
6.5 s; visual: 0.8–1.35 s on the robber's hand (object unclear), 4.0/5.2 s false boxes on counter items, 6.5 s the handgun.
The existing rule is satisfied, so the alarm stays on for this clip (Demo mode only).
**Verified** (frame-stepped 1/30 s, box-border pixels at the trace coordinates): first confirmed red box on screen 0.900 s,
banner 0.900 s, siren latch 0.900 s; nothing at load; still latched at 2.5 s until Silence. Real-time playback in the hidden
browser pane showed the banner at 1.4 s because rAF is paused when the pane is hidden (timeupdate-only); in a visible
browser the player ticks every frame.
**Tests** — NEW tests/test_weapon_clip_trace.py (4). Full suite **325 OK** (software-tests-20261023e.txt); protected 220/0/0.
Backups: backups/claude-weapon-clip-fix-20261023/. Add-on zip now also carries this clip's trace + boxed copy (≈27 MB).
Other clips, live monitor, detector, conf, weights, thresholds and policy unchanged. Not committed/pushed.

## 2026-10-25 — push current version incl. demo clips to private GitHub (GG20112004/RoadWatch, main)

**State** — branch main, origin https://github.com/GG20112004/RoadWatch.git, local = origin/main (d8740d7) before commit.
Full suite **325 OK** (storage/training/software-tests-20261025a.txt); Node tests pass; protected 220/0/0.
**.gitignore** (backup: backups/gitignore-before-demo-videos-20261025.txt) — ONLY the DEMO_VIDEOS rules changed: removed the
three DEMO_VIDEOS ignore lines; added `!DEMO_VIDEOS/**/*.mp4` and `!DEMO_VIDEOS/**/*.avi` after the global video ignores.
Everything else still ignored (weights/artifacts, storage/, data/ media, other videos incl. the Wikimedia .webm).
**Demo clip provenance** (by SHA-256 against manifests): SCVD Kaggle (shop robbery), UCF-Crime CCTV (fight, zone),
MOTChallenge (crowd), Zenodo traffic recordings (fall), Overhead Traffic Anomalies (wrong-way incident), ACCIDENT benchmark
(T-bone), Roboflow supervision examples (accident normal, wrong-way normal). No news-site, bodycam or shooting footage.
**Staged audit** — 30 files, 141 MB (13 clips + wrong-way timestamps + code/tests/docs/worklog). No weights, storage/,
data/ media, LIVE_UPLOAD_CLIPS, RoadWatch_share, Wikimedia clip, .env or credentials; only credential-style text is this
worklog quoting the fake test fixture. Largest file 53 MB (crowd incident; under GitHub's 100 MB limit).
**Private check** — anonymous GitHub API and web page both 404; authenticated ls-remote works → repo private.
**Pushed** — commit 9624ea3 pushed to origin/main (d8740d7..9624ea3). GitHub warned (not rejected) that
DEMO_VIDEOS/RULES_crowd_risk/incident.mp4 (53.4 MB) exceeds its recommended 50 MB. After push: ls-remote main = local HEAD
9624ea3; anonymous API still 404 (private); 17 DEMO_VIDEOS files tracked; no weights/storage/.webm tracked (only
artifacts/MODELS.md). This line is a local, uncommitted log entry.

## 2026-10-25 — local login gate and access record (not pushed; awaiting Gowri's confirmation)

**Added** — dashboard/auth.py (users in storage/auth.json as salted PBKDF2-SHA256, 310,000 iterations, constant-time
check; lockout 30 s after 5 wrong attempts in a row, derived from the log so it survives refreshes; attempts during a
lockout do not start a new count; append-only SQLite access log storage/access_log.sqlite3 with triggers refusing
UPDATE/DELETE; connections closed after each use). dashboard/login_panel.py (sign-in form before anything renders,
"run scripts/set_login.ps1" message if auth.json is missing, sidebar user + Log out, one 'view' record each time Live
monitor / Alerts and evidence / Demo mode is opened, admin-only Access log tab with username/date filters, CSV download
and the file's SHA-256, honest local-record wording). dashboard/set_login.py + scripts/set_login.ps1 (hidden password,
entered twice; never printed or logged). command_center.py: gate after page setup; Access log tab only for admins.
README: "Sign-in and access record" section. No .gitignore change needed (storage/ already ignored).
**Not changed** — detectors, demo behaviour, alarm, chart, blockchain, other features; 220 protected files unchanged.
**Tests** — NEW tests/test_login.py (10: hashes only in users file, correct/wrong password, missing auth.json, lockout +
expiry + other users unaffected, attempts during lockout, append-only + no password/hash/salt in the log file, app gate
shows nothing before login, admin sees Access log / viewer does not, logout returns to the gate, viewer refused by the
page function). NEW tests/auth_test_support.py; the 22 existing app-level tests in test_dashboard.py, test_area_setup.py
and test_traffic.py now start signed in as a viewer via `signed_in_app()` (server-side session; their access records go
to a temp file). Full suite **335 OK** (software-tests-20261025b.txt); Node tests pass; protected 220/0/0.
**Browser** — 8501 restarted: shows only the "run set_login.ps1" message (no users yet). Throwaway test users on a
separate 8502 instance (scratchpad auth + log, deleted after): wrong password → message; admin sign-in → sidebar user,
Access log tab (records appear), Demo mode player/banner/siren latch work after login; logout → gate; viewer → no
Access log tab. Test log file contained 0 passwords/hashes/salts. Backups: backups/claude-login-20261025/.

## 2026-10-25 — regression check of the login gate (check and report only; nothing fixed, committed or pushed)

**Baseline vs 9e1bbdf** — 6 modified (CLAUDE_WORKLOG.md, README.md, dashboard/command_center.py, tests/test_area_setup.py,
tests/test_dashboard.py, tests/test_traffic.py) + 6 new (dashboard/auth.py, login_panel.py, set_login.py,
scripts/set_login.ps1, tests/auth_test_support.py, tests/test_login.py). command_center.py: gate inserted after page setup
+ admin-only Access log tab + section-view records (diff shown to Gowri). 3 old test files: only 22 `AppTest.from_file(`
→ `signed_in_app(` swaps + 1 import each; no assertion changed. No diff in edge/, shared/, DEMO_VIDEOS/, artifacts/MODELS.md,
blockchain/ or other dashboard panels. Protected 220/0/0. Weights 33/33 byte-identical to MODELS.md (22 Oct). Thresholds
from source files: accident 0.70, fight 0.50 (also rules_fight.THRESHOLD), weapon 0.30; live gate accident ≥0.6 /
fight >0.8, runs ≥ 2; weapon "not passed to the alarm gate"; git object hashes of alert_policy, weapon_detector,
road_video_check, live_monitor identical to 9e1bbdf.
**Tests** — 325 test methods at 9e1bbdf, 335 now; none removed/renamed; skip markers 7 → 7 (conditional, 0 skipped in run);
335 OK (software-tests-20261025c.txt); 3 Node tests PASS.
**Behaviour (isolated 8502 instance: temp copy of incidents DB, throwaway users/log; ledger files backed up/restored)** —
front screen as before (F1 79.7%/93.0%, "No camera connected"; 1 pending = acknowledged by "shreyas" 24 Oct 09:31 UTC,
before the login work). Demo mode 13/13 clips load, no "unavailable", no expected-alarm text, no status table; incident
banners at accident 1.28, wrong-way 13.5, fight 12.5, zone 29.8, fall 17.2, crowd 11.6 (exact: off at −0.02 s, on at
+0.01 s), red marker 0 → >2,000 px, latched until Silence; normals never banner. Weapon shop clip: banner off at 0.88 s,
on at 0.91 s (first confirmed box 0.9 s, boxed copy). Street-CCTV entry and SIMULATED ALARM TEST work. Sound on / Test sound
after login: audio unlocked (status texts from success path); audibility not heard. Live upload via the real file input
(files taken from the player's media URLs, byte sizes = originals): accident 6 s clip — run 1 lost to model warm-up, run 2
full clip, no alarm (as 23 Oct: 1 of 3 runs); fight + own model — alarm panel 12.0 s, ANOMALY DETECTED 12.2 s after
monitoring start (23 Oct: 12.8 s), live chart shown, cleared after 5 s. Alerts: evidence + hash match, acknowledgement
saved (test copy), simulated ambulance Queued → Accepted → Completed. Blockchain (node started for the check): connected
chain 31337, initialized, record → "transaction confirmed", verify → matches; edge.demo_blockchain: original matches,
changed copy does NOT match, duplicate prevented, production DB not modified.
**Login** — direct URL without login: only the sign-in form (0 iframes/videos/images/charts/tabs, no sidebar). Wrong password
rejected; admin + viewer sign-in OK; admin sees Access log (7 records, filters, CSV, SHA-256, no edit/delete); viewer
does not. Access log had failed_login, login, logout and view (Live monitor, Alerts and evidence, Demo mode); 0 of 7
password/hash/salt strings in the file. Lockout covered by unit tests only (not exercised in the browser).
**FAIL — after Log out in the same browser tab**, the sign-in form appears but the old tab headers (Live monitor / Alerts /
Demo mode / Details / Access log + Details sub-tabs) stay visible above it and 5 hidden 0×0 image elements remain in the
DOM; their /media URLs return 404 (no content retrievable); no video, player iframe or chart remains. A fresh page load
is clean. Likely cause: run_every fragments (camera panels) keep the old layout alive after st.stop(). NOT fixed (report-only
task). Cleanup: 2 test uploads removed, 0 evidence files created, incidents.sqlite3 + ledger/deployment.json byte-identical to
before, blockchain_check.json restored, node and 8502 stopped, protected 220/0/0. Not committed, not pushed.

## 2026-10-25 — logout fix, then push of the full current version (Gowri approved both)

**Logout fix** (backup: backups/claude-logout-fix-20261025/) — dashboard/login_panel.py: Log out still records the event and
clears the session; it now also sets a one-time flag, and the sign-in page emits `window.parent.location.reload()` once
(components.html), so the browser loads a fresh page. Cause of the leftovers: the old layout stayed alive in the same tab
(auto-refreshing camera panels). tests/test_login.py: the existing logout test also asserts exactly one reload is emitted and
none on a later rerun (no new test, count stays 335). Streamlit 1.64 prints a deprecation note for components.html; it works
in the pinned version. Verified on an isolated 8502 instance with an uploaded video running: after Log out the page really
reloaded (JS marker gone) and showed only the sign-in form — 0 tabs, 0 images, 0 videos, 0 iframes, 0 charts, no sidebar;
logout recorded. Test upload removed. No detector, demo, alarm or blockchain change.
**Checks** — 335 Python OK (software-tests-20261025d.txt), 3 Node PASS, protected 220/0/0.
**Pre-push audit** — 12 files, 212.7 KB (CLAUDE_WORKLOG.md, README.md, dashboard/command_center.py, dashboard/auth.py,
login_panel.py, set_login.py, scripts/set_login.ps1, tests/auth_test_support.py, test_login.py, test_area_setup.py,
test_dashboard.py, test_traffic.py). 13 DEMO_VIDEOS clips and CODEX_WORKLOG.md already tracked, unchanged. No file > 100 MB.
check-ignore: storage/auth.json, storage/access_log.sqlite3, incidents DB, evidence, weights, data/external, .env ignored;
RoadWatch_share is outside the repo folder. Secrets scan: none (only the known fake test URL quoted in this log); no
throwaway test password strings in any committed file. .gitignore unchanged.
**Pushed** — commit 814b547 ("Local login gate, access log, and clean logout"), 9e1bbdf..814b547 to origin/main. After push:
GitHub main = local HEAD 814b547; anonymous API and web page 404 (private); 734 tracked files, 172.6 MB working size,
~146 MiB of git objects. **Clean clone from GitHub** (temp folder): HEAD 814b547, 734 files, 13 DEMO_VIDEOS clips, no
auth.json, clean status; started on 8503 → only the sign-in page; with a throwaway user (temp auth, deleted after) Demo mode
loaded without exceptions or "unavailable" and lists all 13 clips + the street-CCTV entry + SIMULATED ALARM TEST
(15 options). Playing the AVI / MPEG-4 Part 2 clips and the street-CCTV entry in a bare clone still needs the share zips
(FFmpeg + browser copies), as SETUP_FOR_TEAMMATE.md says. Clone, temp user and 8503 removed; main dashboard 8501 restarted
on the fixed code. Gowri has no real user yet: run scripts\set_login.ps1 before signing in.

## 2026-10-28 — review of the teammate's copy (RoadWatch_friend_version) — NOT run yet

**Source** — Downloads\RoadWatch-main-20261028T133829Z-1-001.zip (1.79 GB, 3,497 entries) and -002.zip (233 MB, 2 entries:
r2plus1d_18 backbone + one fight candidate). Both CRC OK; one top folder RoadWatch-main; no absolute/`..` paths, no symlinks.
Extracted (path-checked) to Documents\RoadWatch_friend_version\RoadWatch-main (3,499 files, 2.2 GB). Gowri's project, repo
(30b61a5, clean) and storage were not touched.
**Completeness** — 33/33 weights identical to Gowri's artifacts/MODELS.md; 13/13 demo clips identical; none of Gowri's 734
tracked files missing. Differences: DEMO_VIDEOS/README.md and the wrong-way timestamps JSON (line endings only).
**Changes vs Gowri's 30b61a5** (ignoring CRLF): 24 files changed, 14 new code/test/doc files + blockchain/build JSON,
181 __pycache__ .pyc (none matches its source → Python would recompile; recommend deleting). Features: (1) upload warning
gate (camera_panel.py); (2) opt-in live "possible weapon + sustained crowd" escalation that CAN sound the siren on live
cameras (shared/weapon_crowd_escalation.py, edge/live_monitor.py, alert_policy.emit) — changes the "weapon never alarms on
live" policy; (3) security: TOTP MFA required for admin/operator (pyotp, qrcode), roles viewer/operator/auditor/admin
(shared/rbac.py), 15-min idle timeout, hash-chained access log with schema migration + verify/anchor-on-local-blockchain.
**Risk scan** — no network calls except the existing local Hardhat RPC; no new shell execution; deletions only of the
upload's own invalid file (existing) and the tamper demo's own output copy; tamper demo works on copies only.
New dependencies: pyotp, qrcode[pil]. Credentials: their storage/auth.json ships 1 admin with password hash AND a
plaintext TOTP secret (teammate should re-enroll MFA / change password); their access log (11 rows) also shipped.
Awaiting Gowri's go-ahead before running anything.

## 2026-10-28 — test run of the teammate's copy on port 8502 (Claude)

- Deleted the 5 `__pycache__` folders. Created this folder's own `.venv` from the base CPython 3.11.15, with a `.pth` file that borrows the installed packages from Gowri's existing venv (read-only). pip installed only pyotp 2.10.0 and qrcode 8.2 into this `.venv`.
- Renamed the teammate's `storage/` to `storage_teammate_original/` and left it untouched. It holds their auth.json, with a plaintext TOTP secret, and their access log. The new `storage/` has copies of the non-sensitive derived files only: demo previews, integration reports, model_status_extra.json and the smoke evidence JSON.
- Created two throwaway users, `tester_admin` (admin, MFA) and `tester_viewer`. Their secrets are kept outside this folder.
- Started the copy with `run_dashboard.ps1 -Port 8502`. Signing in with password + TOTP worked.
- Upload warning (Live monitor > Upload a video as live camera):
  - The warning shows as soon as the section opens. The uploader is disabled until "I understand; enable video selection" is ticked, and a file injected into the disabled uploader was ignored.
  - After choosing a file: the "Selected: … will not be saved or analyzed until you proceed" line, plus the Cancel and Proceed buttons.
  - Cancel cleared the file and the tick, and saved nothing.
  - Unticking after choosing a file hid Proceed and showed "Clear selected video".
  - Re-ticking and clicking Proceed added the camera "Video: accident_demo_test" (6 s). It was saved to storage/uploaded_videos, and Start camera ran it to "Video finished" with no live alarm.
- Demo mode: the "Accident · incident" clip played and showed "ANOMALY DETECTED: Accident" with Silence alarm.
- Gowri's project (git status clean) and its storage were not touched. Server stopped afterwards.

## 2026-10-28 — Demo mode entry "Possible weapon or toy" (Claude)

**Request** (Gowri): add one clip, a person walking with a toy gun, to Demo mode. The trace must be the real output of the unchanged weapon detector, with no siren and no red marker: orange experimental banner and boxes only. Caption exactly "Possible weapon or toy: cannot tell, human review needed". Change nothing else, and do not push.

**Clip** — `DEMO_VIDEOS/EXPERIMENTAL_weapon_or_toy/pexels_8747604_father_children_water_guns.mp4`, copied from `Documents/toygun_candidates/`.
- SHA-256 89fbc9f6…33c8; 3840x2160, 25 fps, 199 frames, 7.96 s.
- Source: Pexels 8747604 by Pavel Danilyuk (Pexels License). Under the licence the people must not be shown negatively, so the entry presents the clip as benign family play.
- The clip shows a father walking with two children who hold water guns. It is not a single person on a street.
- Provenance and the human visual-review note are in `manifest.json` next to the clip.

**Detector run** — unchanged `work/weapon/demo_trace.py`, with current weights `07945f86…` (matches artifacts/MODELS.md), conf 0.30, the existing two-in-a-row rule, 12.5 samples/s. The trace is `work/weapon/demo_traces/89fbc9f6….json` and the boxed copy is `storage/dashboard_demo_previews/89fbc9f6…-weapon-boxes.mp4` (+ receipt).
- **Result:** 1 box in 100 samples, at 5.92 s with score 0.37, unconfirmed. 0 candidates. Peak score 0.37.
- **Visual review:** the box sits on the adult's hand. Neither water gun was boxed in any sample, so in practice the detector missed both toys. No box was drawn or edited by hand.

**Code** (backups with SHA256SUMS in `backups/weapon-or-toy-demo-20261028/`):
- New `dashboard/weapon_or_toy_demo.py` checks the clip hash, the trace hash, model and threshold, and the preview receipt.
  - Its payload has no siren, no red marker and no flags. It gives one orange banner per rule candidate (none on this clip).
  - If the boxed copy is missing, a "Prepare boxed playback" button redraws it from the recorded trace. No detection runs, and the button was tested.
- `dashboard/demo_panel.py`: the new entry sits after the street CCTV weapon entry and before the simulated test.
- `dashboard/demo_player_component/index.html`: an alarm entry with `siren:false` shows the banner but does not latch or sound. No existing clip sets this flag.
- New `tests/test_weapon_or_toy_demo.py`: 6 tests.
- **Not changed:** other clips, verification.json, thresholds, weapon policy, live alarms, the upload warning, edge/.

**Checks:**
- Full suite: 371 tests with 7 failures and 14 errors (log: storage/software-tests-20261028-toy.txt). With my two edited files restored from backup and my new test removed, the failure list is identical. The failures were already there in this copy: missing data/road_demo, OTA/UMN and third_party/teammate-hads files, a Windows temp short-path quirk, and the teammate's upload-labels and crowd-timer tests.
- The new tests pass. Node: 3 PASS.
- Protected files: 220 checked. Before and after are identical (41 changed + 22 missing relative to the 21 Oct baseline, all already present before this work). The full snapshot diff shows only the intended files.
- **Browser on 8502:** the entry shows the exact caption, the orange experimental warning, the observed counts and the score chart. Playback showed no banner, no siren and no Silence button.
- Server stopped. Nothing pushed. Gowri's older project not modified; its protected baseline JSON was only read.

**Package for the teammate** (outside the project folder, in C:\Users\Shree Gowri\Documents):
- `RoadWatch_friend_version_updated-part1-of2.zip` (1,802,695,765 bytes, 2,373 entries) and `RoadWatch_friend_version_updated-part2-of2.zip` (370,152,426 bytes, 784 entries).
- The total is about 2.07 GiB, so it is split into two independent zips; extract both into one folder. CRC checks are OK and an entry scan found no excluded paths.
- Excluded: storage/ (103 MB), storage_teammate_original/ (65 MB, the teammate's logins, MFA secret and access log), .venv/, edge/ and shared/ __pycache__, any auth.json and .env (none outside storage). No node_modules exists.
- A PACKAGE_NOTES.txt added at the zip root explains the exclusions and setup.

admin user created: gowri

## 2026-10-28 — MFA made optional for demos (Claude)

- **Backups** (with SHA256SUMS) in `backups/mfa-optional-20261028/`: dashboard/auth.py, dashboard/login_panel.py, dashboard/set_login.py, tests/test_login.py, tests/test_mfa.py, CLAUDE_WORKLOG.md.
- **auth.py:**
  - New setting `ROAD_REQUIRE_MFA`, off by default. With it set to 1/true/yes/on, admin and operator accounts must have MFA again, exactly as before.
  - New `password_step` and `complete_mfa_login` for a two-step sign-in. The existing checks moved into `_finish_login`: TOTP, replay protection, access-log records and lockout. `attempt_login` is kept.
  - PBKDF2 hashing, the 30 s lockout after 5 wrong attempts, the access log and its hash chain, and the roles are unchanged. No default password was added.
- **login_panel.py:**
  - The form asks only for username and password. An "Authenticator code" step appears only after a correct password, and only for a user with MFA enrolled.
  - Pending state holds the username and a time, never the password, and expires after 120 s. A Back button returns to the first form.
- **set_login.py:** the helper requires `-Mfa` for admin/operator only when `ROAD_REQUIRE_MFA` is on.
- **Tests:** 5 new MFA unit tests and 4 new sign-in tests; the sign-in helper was updated for two steps, and the "admin without MFA is refused" test now runs with the setting on.
  - Full suite: 379 run, with the same 21 failures and errors as before (identical list). Log: storage/software-tests-20261028-mfa-optional.txt. Node: 3 PASS.
- **Dashboard** restarted on 8502:
  - The sign-in screen shows only Username and Password, and tester_viewer (no MFA) signed in with password only.
  - gowri (MFA enrolled) still gets the code step. Server left running. Not pushed.

MFA removed from user gowri (storage/auth.json backed up to storage/auth.json.bak-20261028-before-gowri-mfa-removal). gowri signed in on 8502 with password only (admin).

## 2026-10-29 — 3 team-staged clips in Demo mode, "Possible weapon or toy" A/B/C (Claude)

**Clips:** copied, not moved or edited, from `Downloads/fake gun datasets/` into `DEMO_VIDEOS/EXPERIMENTAL_weapon_or_toy/`. The original and copy SHA-256 are identical for all three. The other 3 files in that folder were not used.
- A = `WhatsApp Video 2026-10-29 at 4.25.52 PM.mp4` → `staged_fixed_camera_lane_A.mp4`: b093b6a3…a0ed, 34.47 s, 1033 frames.
- B = `… 4.25.53 PM (2).mp4` → `staged_fixed_camera_lane_B.mp4`: cfe26088…591b, 10.83 s, 324 frames.
- C = `… 4.25.53 PM.mp4` → `staged_fixed_camera_lane_C.mp4`: 27d50eaf…699f, 18.93 s, 567 frames.
- All are 1024x576 at about 29.9 fps.

**Manifest:** new `staged_manifest.json` with one record per clip: source text as given, licence "Own work, used with consent", original name and hash, recorded model, threshold and trace, a human visual-review note, and siren false. The family-walk `manifest.json` is unchanged.

**Overlap check:** no match in 20 video files (by hash) or in 501 text records (by hash and name), including every data/evaluation frozen-test manifest and data/training/weapon_yolo/manifest.json. The weapon training source is data/external/weapon_us_mock_attack, and the weights (21 Oct) predate these clips (29 Oct). The training images are not in this copy, so frame-level overlap could not be hashed; by date and source it is impossible.

**Detector:** unchanged `work/weapon/demo_trace.py` (weights 07945f86…, conf 0.30, about 10 samples/s, existing two-in-a-row rule). Traces are in `work/weapon/demo_traces/<sha>.json` and boxed copies in `storage/dashboard_demo_previews/`.

| Clip | Samples with box | Boxes | Confidence | First / last box | Confirmed samples | Candidates |
|---|---|---|---|---|---|---|
| A | 18 / 345 | 19 | 0.31–0.65 | 5.81 / 25.32 s | 5 | 4 |
| B | 9 / 108 | 9 | 0.31–0.36 | 0.00 / 2.81 s | 5 | 3 |
| C | 143 / 189 | 150 | 0.30–0.53 | 0.20 / 18.83 s | 137 | 5 |

**Human review of the exact boxes:**
- **A:** the held toy is boxed at about 5.9, 6.4, 11.0 and 24.8 s. The 19.4 s candidate and the peak box (0.65 at 20.2 s) are on a passing adult's hand. The toy is unboxed in most samples.
- **B:** 8 of 9 boxes, including all 3 candidates, are on a fixed spot on a wall at the far end of the lane. One unconfirmed box (2.8 s) is on the toy.
- **C:** 142 of 150 boxes, including the candidates, are on the same far wall spot. The toy is boxed only at about 6.2 s and 13.9–15.5 s.

**Note for Gowri:** the frames also show other people. A has a passing adult with a backpack at about 19–21 s and a person sitting by the steps; B and C show the seated person; C has a motorcyclist at about 18.8 s. Consent for them should be confirmed.

**Code:** backups (SHA256SUMS) in `backups/weapon-or-toy-staged-20261029/`.
- `dashboard/weapon_or_toy_demo.py`: adds `staged_entries()`, and `toy_record`/`render_toy_demo` now accept a manifest record. The default family entry renders as before, with the same key and caption. Adds `observed_detail()`, computed from the trace.
- `dashboard/demo_panel.py`: lists A/B/C after the family-walk entry and before the simulated test.
- `tests/test_weapon_or_toy_demo.py`: 7 new tests, and the order assertion was updated.
- The player's no-siren guard (`index.html`), thresholds, policies and other entries are unchanged.

**Checks:**
- Full suite: 386 run, with the same 21 failures and errors as before (identical list). Log: storage/software-tests-20261029-staged-toy.txt. Node: 3 PASS.
- Protected 220: same 41 changed + 22 missing as before.
- **Browser on 8502** (signed in as gowri): A, B and C render with the exact caption and computed counts. A at the 5.9 s candidate shows the orange banner with no siren, no Silence button and no red marker. Server left running. Not pushed.

## 2026-10-29 — weapon-or-toy banner: small note line removed (Claude, display only)

- **Removed** the small line "No siren · recorded detector box, not a verified detection · the system cannot tell a weapon from a toy" from under the orange banner title of the weapon-or-toy entries (family walk and staged A/B/C). It was not moved and nothing replaces it.
- **Backups** (SHA256SUMS) in `backups/weapon-or-toy-banner-note-20261029/`.
- **Files changed:**
  - `dashboard/weapon_or_toy_demo.py`: `BANNER_NOTE = ''`.
  - `dashboard/demo_player_component/index.html`: on the banner-note line, `||` became `??` so an empty note shows no `<small>` line. A missing note still gets the default text, so other entries are unchanged.
  - `tests/test_weapon_or_toy_demo.py`: one new test.
- **Unchanged:** the siren guard (`if(a.siren!==false)fire()`), alarms with siren false and marker false, traces, thresholds, labels and other entries.
- **Checks:**
  - Full suite: 387 run, with the same 21 failures and errors as before (identical list). Log: storage/software-tests-20261029-banner-note.txt. Node: 3 PASS.
  - Protected 220: unchanged (41 changed + 22 missing as before).
  - Dashboard restarted on 8502 and checked as gowri on staged clip A: the banner shows only its title (no small line), the Silence button stays hidden and no siren fires. Left running. Not pushed.

## 2026-10-29 — push preparation for a new private repo (Claude), STOPPED before push

- **Repo state:** this folder has a local git repo (created 28 Oct, no remote). The unpushed commit was amended to `3cee257`; there is still no remote.
- **.gitignore** (backups in `backups/gitignore-push-20261029/` and `backups/push-final-20261029/`):
  - Added storage_teammate_original/, **/auth.json, *.env, *.bak-*, access-log files and exports, *mfa-qr*.png, keystores and SSH keys.
  - `tools/video-runtime/` (bundled ffmpeg, 84 MB) is now tracked because Demo mode needs it.
  - The model weights (1.9 GB) stay out, with a "Model weights" section in README (RoadWatch_models.zip from the team Drive, plus a check command; no link or password).
- **Secret scan** of all 775 committable files: no real secrets. Only dummy test URLs with fake credentials in 4 test/log files.
- **Size:** about 290 MB. Largest files: ffmpeg 83.6 MB and the crowd incident clip 53.4 MB; none over 100 MB.
- **GitHub CLI** is not installed on this PC, so no repo was created.
- **Fresh-clone test** (local clone of 3cee257, no weights, no storage), every Demo entry run through the app:
  - All entries load, and every "Prepare…" button works with ffmpeg only.
  - **Fails:** "street CCTV robbery". Its boxed preview (storage/dashboard_demo_previews/karachi-weapon-boxes.mp4) and its source .webm are not in this copy at all.
  - **Degraded:** the shop-robbery AVI entry plays without boxes or siren (its boxed copy lives in storage/). Accident and wrong-way play without a score chart (their traces are in storage/integration).
  - Clone deleted. Waiting for Gowri's decision before any fix or push.

## 2026-10-29 — demo files made clone-complete; fresh-clone test passed (Claude); push still waiting for the GitHub CLI

- **Copied read-only from Gowri's old project** (old project unchanged, git status clean before and after); each copy's SHA-256 is identical to the original:
  - storage/dashboard_demo_previews/karachi-weapon-boxes.mp4 (0d13e822…)
  - its receipt karachi-weapon-boxes.json (95c6f876…)
  - work/weapon/karachi/inference.json (975b9780…). This is the byte version the receipt pins; the copy's previous file was the same content with LF line endings, backed up in backups/push-derived-20261029/.
- **Regenerated** the shop-robbery boxed copy from its recorded trace with the unchanged work/weapon/demo_trace.py draw() (no detection).
- **Tracked an EXPLICIT list of 16 derived demo files**: 6 boxed previews + 6 receipts in storage/dashboard_demo_previews, and the 4 score-chart report.json files the app reads (accident and wrong-way, incident and normal). The rest of storage/ stays ignored (auth.json, access log, uploads, evidence, other reports). The secret scan on these 17 files found 0 hits.
- **.gitattributes:** `work/weapon/**/*.json -text` and `storage/**/*.json -text`, so hash-pinned JSON keeps its exact bytes on checkout (core.autocrlf is true here). The 4 new traces were re-added byte-for-byte.
- **Fresh-clone test** (local clone of commit 9febb64, no weights, no logins):
  - All 19 Demo entries have video, trace and hash OK.
  - The full app.py signed in with a throwaway admin created through dashboard.set_login (password never shown), opened Demo mode and loaded all 19 entries with no errors and no "Demo pack unavailable". The clone dashboard served the sign-in page on 8503.
  - Clone, test login and 8503 server deleted afterwards.
- **Protected 220:** unchanged (41 + 22). No code, detector, threshold or demo behaviour changed.
- **Not pushed:** the GitHub CLI is still not installed on this PC.

## 2026-10-29 — pushed to the new private repo GG20112004/RoadWatch-final (Claude)

- Gowri created the empty private repo on github.com. I added it as `origin` and pushed `main` with plain git and the stored Git credential (no gh, no force, no token handled). Pushed commit: `0846d7a`.
- **Before the push:** a fresh-clone table of 0846d7a showed all 19 Demo entries with video, trace and hash OK.
- **Not public, checked before and after the push:** anonymous web page 404, anonymous API 404, anonymous git refused.
- **Verified from a fresh GitHub clone:**
  - 791 files are present: DEMO_VIDEOS (including EXPERIMENTAL_weapon_or_toy with 4 clips and both manifests), work/weapon/demo_traces (5), work/demo_rules/pack_traces, verification.json and RULES_DEMOS.json, 71 test files, scripts, bundled ffmpeg and artifacts/MODELS.md.
  - storage/ holds only the 16 listed derived files. Absent: auth.json, databases, access logs, .env, keys, MFA QR, weights, storage_teammate_original, .venv, backups.
  - The 19-entry table is all OK again.
  - Secret scan: only the known dummy test URLs, plus PEM header strings inside the ffmpeg binary (no key data).
- **Size:** pushed git data about 306 MB; checkout about 390 MB. GitHub warned (not rejected) about 2 files over 50 MB: ffmpeg 83.6 MB and the crowd clip 53.4 MB.
- The temporary clone was deleted. This log entry is pushed as a follow-up commit.
