# Codex project worklog

## 18 October 2026 — approved dataset acquisition started

Gowri explicitly chose Codex to run downloads from `DATASET_PLAN.md`. Read that
plan and Claude's worklog first. Network access granted for this turn. All new
dataset payloads go into `data/external/<dataset>/raw/`; dataset receipts include
URLs, sizes, SHA-256, terms/provenance and completion state. Acquisition helpers
are isolated under `work/dataset_acquisition_20261018/`. Existing application code,
weights, evaluation manifests and production databases are not modified.

No author-access requests will be submitted, no training will run, and no final
test split will be claimed before scene review and cross-dataset deduplication.
RWF-2000 and NTU CCTV-Fights remain pending Gowri's author approval. This session
starts with public SCFD, unused UCF subsets, TAD host check, additional road-fall
scenarios and OTA events; CADP/crowd source availability will also be checked.

## 18 October 2026 — acquisition checkpoint and background runner

SCFD completed: 300 MP4s +3 metadata/terms files, 91,552,970 bytes; source Git blob
hashes and local SHA-256 recheck passed. CADP annotations/release terms acquired;
footage link404/preview unresolved. Eleven completed new UCF originals passed
pinned upstream LFS SHA-256 checks; 85 originals selected in total, scene/event
review pending. Full UCA publisher annotations and README preserved, cached JSONs
match pinned publisher bytes. No final split roles assigned.

Slow large transfers were switched to resumable exact HTTP ranges. Initial
foreground acquisition attempts stopped cleanly before starting one managed
runner, `work/dataset_acquisition_20261018/run_batch.py` (Codex session93835).
TAD/UCF/OTA running, falls and UCSD queued behind them; dataset receipts remain
incomplete until helpers finish. Live status and exact paths are in
`DATASET_DOWNLOAD_STATUS.md`; heartbeat/job states in `batch-status.json`.
RWF/NTU access requires Gowri; ShanghaiTech deferred. Full details appended to
CLAUDE_HANDOFF.md section11. No app/model/training changes, no inference, no
installed packages and no camera/alerts/tests run. Claude must avoid active helper,
status and download files until runner completion; read-only inspection is fine.


### 19 October 2026, 09:56 IST — Codex: ucsd download complete

<!-- codex-dataset-complete:ucsd:6b87dbe020705a6ea80fc71b8bd16b8fce005c28c15163c3f2ef82de769c86e3 -->
Verified 2 receipt entries / 740,311,211 bytes against saved SHA-256 digests. Receipt: `data/external/ucsd/receipt.json`. Published MD5 was verified by the helper; archive remains unextracted. No training, splits, labelling or changes to Claude-owned training paths by Codex. Dedup/exclusion review belongs to Claude. Live status: `DATASET_DOWNLOAD_STATUS.md`.


### 19 October 2026, 09:57 IST — Codex: download recovery, no training changes

Stopped old Codex acquisition exec session93835 (runner51376 and its owned workers) before helper edits; preserved all cached prefixes/chunks. Archived helper/status versions under `work/dataset_acquisition_20261018/backup_20261019/`. New single runner PID24184 is in Codex exec session47444; canonical live state remains `batch-status.json` and `DATASET_DOWNLOAD_STATUS.md`.

Common ranged downloads now use60-second network timeouts,300-second range deadlines, eight attempts and exponential backoff capped at30seconds. TAD resumes the existing3,511,681,024 bytes of partial prefix/chunk files; no restart from zero. CRC verification and dataset receipt remain required. Falls has longer timeouts/retries too. OTA rechecks and reuses its completed38-frame event; subsequent bounded HTTP ranges are cached with SHA-256 to survive retries. No new event labels or splits assigned. UCF continues its existing85-source selection, reusing the70 completed originals present at recovery.

Exclusive Windows file locks now protect both runner and individual helpers from duplicate writers. The runner rechecks receipt SHA-256 digests on completion, retains existing TAD/fall CRC and UCSD MD5 rules, performs the UCF upstream LFS audit before declaring UCF complete, and appends one dated completion note per dataset to this section and CODEX_WORKLOG.md. UCSD is already complete and its payloads were rechecked; see its dated note above. Remaining jobs are not yet declared complete.

`powercfg /change standby-timeout-ac 0` was attempted exactly as requested but Windows denied the required permissions; no system sleep-policy change was made. A tested `SetThreadExecutionState(ES_CONTINUOUS | ES_SYSTEM_REQUIRED)` request now holds the machine awake for the runner lifetime and is released when it stops. Keep laptop plugged in and Codex open; manual sleep/lid closure is outside that request.

Verification: all modified acquisition helpers compile; duplicate writer is refused; keep-awake request accepted/released in smoke check; completed UCSD SHA-256 receipts still match; DNS resolution for Drive/HF/Zenodo and public HF HTTP200 succeeded. No package installs, app changes, model inference or training by Codex. No TAD/UCSD archive extraction. Raw falls use the same existing bounded ZIP-member-to-MOV acquisition/CRC workflow. Protected Claude paths `data/training/videos/scfd/`, `data/training/scfd-fight-pilot.json`, `artifacts/models/training/runs/` and `storage/training/` were untouched.

RWF-2000/NTU author access requests still belong to Gowri; Claude handles dedup/exclusions and later dataset preparation.


### 19 October 2026, 10:01 IST — Codex: ucf_crime download complete

<!-- codex-dataset-complete:ucf_crime:1d0970187ea186babb2e791c163f2caf23bc79a17c1ec57a816a86e99d4d3b21 -->
Verified 87 receipt entries / 1,705,045,443 bytes against saved SHA-256 digests. Receipt: `data/external/ucf_crime/receipt.json`. All 85 original videos also passed pinned upstream LFS SHA-256/size verification. No training, splits, labelling or changes to Claude-owned training paths by Codex. Dedup/exclusion review belongs to Claude. Live status: `DATASET_DOWNLOAD_STATUS.md`.


### 19 October 2026, 11:35 IST — Codex: tad download complete

<!-- codex-dataset-complete:tad:0696895ee49efe63825b3b2ab5f96a794edfd4af55f5ef98daa626717b19d578 -->
Verified 2 receipt entries / 4,543,583,554 bytes against saved SHA-256 digests. Receipt: `data/external/tad/receipt.json`. Full ZIP CRC check passed; archive remains unextracted. No training, splits, labelling or changes to Claude-owned training paths by Codex. Dedup/exclusion review belongs to Claude. Live status: `DATASET_DOWNLOAD_STATUS.md`.


### 19 October 2026, 11:58 IST — Codex: ota download complete

<!-- codex-dataset-complete:ota:dc1241127613572890283cc5e85b5a835dae78647f46021ca7d360a9e34581e1 -->
Verified 245 receipt entries / 5,025,304 bytes against saved SHA-256 digests. Receipt: `data/external/ota/receipt.json`. Original JPEGs/timestamps and existing publisher annotations retained; no new labels assigned. No training, splits, labelling or changes to Claude-owned training paths by Codex. Dedup/exclusion review belongs to Claude. Live status: `DATASET_DOWNLOAD_STATUS.md`.


### 19 October 2026, 12:12 IST — Codex: road_falls download complete

<!-- codex-dataset-complete:road_falls:3e5c7f7cb4a8510d3ce9366905bbb95c03b138fb0fc8028aa34bc6ac4fe4debd -->
Verified 4 receipt entries / 1,852,128,518 bytes against saved SHA-256 digests. Receipt: `data/external/road_falls/receipt.json`. Existing bounded raw-MOV ZIP-member transfer workflow retained; all four member CRCs passed. No training, splits, labelling or changes to Claude-owned training paths by Codex. Dedup/exclusion review belongs to Claude. Live status: `DATASET_DOWNLOAD_STATUS.md`.


### 19 October 2026, 15:04 IST — Codex: downloads completed; completed training predates data-only reassignment

All requested acquisition jobs finished, with a fresh SHA-256/size audit at
`work/dataset_acquisition_20261018/followup-verification.json`.
Extra UCF: 71/71 MP4s (Assault006/008 recovered). Cutter output: 687 candidates,
432 fight_candidate / 255 calm_candidate, 110 videos, 108/64 sheets, problems [].
These candidate kinds were not new labels assigned by Codex.
Road falls: four scenario-1/2 MOVs (1,852,128,518 bytes), CRC checked.
OTA: 239 original JPEGs / four new category22/23 intervals; the publisher has no
additional unconsumed category25 stationary event. Scoped completion is explicit
in receipt, not six invented intervals. TAD: safe extraction verified, 404 MP4s,
train 261 accident +111 normal / publisher test16+16, directory labels only and no
accident onset/end sidecars. Extraction digest receipt is separate from the
original acquisition receipt; earlier notes saying unextracted are historical.
Four additional sets acquired: BEHAVE outdoor, MOT20-03/05, 100 real ACCIDENT
videos and 1,783 MERL Street Scene frames; total receipt payloads 898,044,782 bytes
plus 752,482,449 bytes range cache, below the25GB new-download budget.
Research/terms/camera/labels/overlap table: `ADDITIONAL_DATASETS_20261019.md`.
No verified stampede/crush-positive labels acquired. New raw sets have no new
RoadWatch split assignments; cross-dataset dedup remains necessary.

Under the EARLIER explicit HANDOVER TO CODEX instruction, before Claude Code's
subsequent data-only reassignment, all four fight stages completed:
- Finalizer exact expected UCF counts: train115/171, val27/23, test23/36.
- Combined SCFD+UCF: train519 (229 fight/290 no-fight), val113 (59/54).
- Readiness ready=true, issues=[]; no frozen test/trainval group overlap.
- Training command: `python -X faulthandler -m edge.train_video --manifest data/training/scfd-ucf-reviewed.json --epochs 25 --batch 8 --seed 154`.
- Run `artifacts/models/training/video_runs/20261019T064927035614Z`:
  R(2+1)D-18 Kinetics400 pretrained; stem/layer1/layer2 frozen, AdamW,
  head LR.001/body.0001, dropout.5, weight decay.01, cosine schedule.
  Existing patience6 stopped normally after epoch7 of requested25;
  validation loss selected epoch1. No training-source edits made.
- Selected validation TP55 FP16 TN38 FN4, precision.7746478873,
  recall.9322033898, F1.8461538462, accuracy.8230088496, n113.
- Frozen street test scored ONCE, fixed threshold.5: TP21 FP6 TN30 FN2,
  precision.7777777778, recall.9130434783, F1.84, accuracy.8644067797,
  n59 two-second windows /14 original recording groups (6 positive,8 negative).
  This is not90% precision/F1 or overall system accuracy.
- Frozen test SHA256 `836286c5e9fcd36b45e9f37d9cdb9961e62d01f024348868a0c9b4b95c042a48`.
  Manifest SHA256 `09c28ff43a19e3bfbc5d6bca84542903b699c7d42b8171a8faca9d60fecb4f34`.
  Candidate SHA256 `af7da0487933e0ef12eaeaa6d1af81d1fbaa8d57f7682b2e2e0567f405d46121`.
- Authoritative reports: run `report.json` and `test-road-fight-test.json`.
  Training report's original `test_evaluated:false` is not modified by eval;
  the separate dated test report establishes that evaluation DID complete.
  DO NOT repeat this candidate's frozen-test evaluation or refreeze its test.
  Candidate remains offline; live models/thresholds were not replaced.

Claude Code now owns `edge/`, `dashboard/`, `tests/`, `data/training/`,
`data/evaluation/`, and `work/ucf_fight/`, plus fight training/eval. Codex has
switched to data-side inventory and dedup only, will not start/stop training or
edit those paths. `work/tad_review/` contains data audit scripts and outputs.
No dashboard/regression/replay tests run by Codex in this transition.


### 19 October 2026, 15:07 IST — Codex: completed data-only TAD inventory and duplicate screening

No downloads remain interrupted: completed receipts audited with SHA-256/size.
No new download initiated for this follow-up. TAD extraction safely reverified
using existing archive/extraction receipts, no files overwritten or executed.
The first repeat verifier hit Windows cp1252 decoding on Chinese filenames;
rerunning it with `python -X utf8` succeeded. This was an audit-tool encoding
error, not a dataset integrity failure.

Outputs (all `work/tad_review/`):
- `tad-inventory.json`:404 videos, file digests, duration/fps/frame count/size,
  source camera description, per-clip camera appearance and review limitations.
  Folder accident/normal categories only; accident start/end frames absent.
  Seven contact sheets screened, ten ambiguous videos sampled at5/50/95%.
  video82, video49, video66 and video31 contain sampled mixtures of CCTV and
  dashcam/handheld-looking aftermath; do not assume all TAD clips are pure CCTV.
  These are camera descriptions, not new anomaly labels.
- `dedup-report.json`:608 videos inspected (404TAD,100ACCIDENT,24UCF RoadAccidents,
  8BEHAVE,2MOT20 and70 local exclusion references); zero decode errors.
  Exact SHA-256 duplicate: new `real_videos/0ThWw_efieo_00.mp4` equals consumed
  `data/evaluation/accident-gallery-03.mp4`. Must remain excluded from final tests.
  52 unconfirmed perceptual pairs,48 multi-frame candidates; includes28 BEHAVE
  within-original-Clip1 pairs and multiple TAD same-camera/shared-recording
  candidates. TAD publisher test `videox_test_T8` matches train `videox3_8/9/11`
  scenes; independent event/recording identity still needs motion/time review.
  Four weak cross-set pairs are not confirmed duplicates (two share one aliased reference).
- `sequence-fingerprints.json`:3065 still images:1783 new Street Scene frames
  plus1282 sampled DETRAC/OTA reference images. No thresholded sequence pair
  hits; this is not proof of independence. Existing25 reference groups listed.
- CADP226 annotation source keys and all2027 ACCIDENT metadata rows compared:
  zero source-ID matches; CADP has no local pixels, so visual comparison cannot
  be completed. All named local video exclusions in DATASET_PLAN.md resolved;
  model-exposure exclusions RWF/SCFD/RLVS remain unconditional.
- `media-fingerprints.json`, `audit.log`, `sequences.log` retain method/evidence.
  aHash Hamming<=8 AND pHash<=12,16..128 frames/video, CPU only.
  Similar fixed backgrounds can collide; sparse sampling can miss duplicates.
  Nothing here certifies a clean split or assigns source groups to split roles.

No anomaly labels, split manifests, training/evaluation, models, thresholds,
application sources or Claude-owned paths changed during this data-only task.
Prior completed fight run/test are logged separately above; no repeat scoring.
Dataset research table remains `ADDITIONAL_DATASETS_20261019.md`.


### 19 October 2026 — Codex: extra2 acquisition and TAD timeline task started

Data-only. Planning found207 remaining UCA street-keyword normal candidates (<=650s) and all50 Abuse videos after existing/consumed/frozen source-ID and known-alias exclusions. Same pinned mteb revision8d783bb55269300114f9773a3c068b48a4940e4a. Publisher source total7,803,401,416 bytes. Abuse042 exceeds650s and is retained because the request says all Abuse;650s restriction applied to normals. New folder data/external/ucf_crime_extra2/ only.75 frozen clip/original references hashed and sampled read-only; any aHash<=8 AND pHash<=12 hit is withheld in screening/, not accepted raw/. Candidate captions/categories are retrieval metadata, not labels. Live progress: extra2/download-status.json; receipt.json lists accepted payloads only, quarantined-receipt.json lists withheld originals. No labels/splits/training or Claude-owned edits. TAD16-frame timestamped sheets are being generated under work/tad_review/timelines/ (max width1280). Confirmed ACCIDENT gallery duplicate0ThWw_efieo_00 marked EXCLUDED in EXCLUDED_SOURCES.json; it is not a TAD filename. Keep laptop plugged in; runner requests temporary system wakefulness. Completion will be logged separately.


### 19 October 2026, 22:25 IST — Codex: extra2 acquisition and TAD timelines COMPLETE

<!-- codex-extra2-complete-20261019 -->
Same pinned mteb/ucf-crime revision; all218 remaining <=650s street-keyword
Normal candidates (including plural forms) plus all50 Abuse fetched and
screened. Total268 files /7,923,871,143 bytes.
Accepted: 249 /7,450,536,913 bytes;
retrieval categories {"Abuse": 49, "Normal_Videos": 200}.
Withheld for conservative frozen-test similarity: 19 /
473,334,230 bytes; categories {"Abuse": 1, "Normal_Videos": 18}.
No errors. All payload sizes/SHA256 match pinned publisher LFS metadata.
The normal keyword match was expanded to plural forms (+15). The exclusion
parser was corrected to expand the plan's shorthand Normal_Videos572/575/580/581/582;
four initially planned consumed trial IDs were removed before any of them was
downloaded. Final selection is218 normals plus50 Abuse, not earlier draft counts.
The one helper was cleanly resumed with verified existing files/chunks and
four bounded media transfers; no duplicate helper ran. Abuse042 exceeds650s,
retained because request explicitly says all Abuse; duration limit is on Normals.

Folder `data/external/ucf_crime_extra2/`:
`receipt.json` lists accepted `raw/` only; `quarantined-receipt.json` lists
withheld originals retained under `screening/` strictly for audit, NOT training.
`selection-manifest.json` records source IDs/captions/exclusion decisions;
`pinned-source-file-metadata.json` pins expected publisher sizes/SHA256;
`frozen-test-fingerprints.json` records75 references (59 windows+16 originals).
Any aHash distance<=8 AND pHash<=12 sampled hit was withheld, including weak
hits; possible false-positive exclusions remain. Sparse no-hit screening does
not prove independence. Frozen manifest digest remained
836286c5e9fcd36b45e9f37d9cdb9961e62d01f024348868a0c9b4b95c042a48. Nothing in the frozen test was changed or refrozen.
All new candidates are TRAINING ONLY pending visual scene/event review; UCF
category/caption is not a verified frame/window anomaly label. No new split role.
Temporary keep-awake request released when helper exited.

TAD review aids: `work/tad_review/timelines/manifest.json` lists404 sheets,
16 frames each, max width1280, timestamps/frame indices burned in,
115,689,944 total JPG bytes. Source SHA256 and sheet SHA256
retained; all sheet dimensions/digests checked. Even samples can miss a brief
event; accident onset/end times still unknown. `EXCLUDED_SOURCES.json` marks
ACCIDENT `real_videos/0ThWw_efieo_00.mp4` as EXCLUDED (exact consumed-gallery
duplicate). This name is not present in TAD, so no fictitious TAD sheet excluded.

Verification: `data/external/ucf_crime_extra2/verification.json`.
No anomaly labels/splits/training, inference or threshold changes. No edits to
Claude Code's edge/, dashboard/, tests/, data/training/, data/evaluation/ or
work/ucf_fight/. No training process started or stopped. Source media preserved.


### 19 October 2026, 22:29 IST — Codex: extra2 recovery complete; additional accident acquisition started

Read CODEX_WORKLOG.md and latest CLAUDE_WORKLOG.md first. Claude owns all application/model/training/test paths, including work/tad_accident/. Codex did not edit or run those. Extra2 resumed ONLY40 failed/missing IDs;228 completed accepted/quarantined rows were carried forward without modifying their payload/sidecar files. Final phase complete:268 videos,7,923,871,143 bytes; accepted249 (200Normal,49Abuse), quarantined19 (18Normal,1Abuse). Independent upstream LFS SHA256/size and frozen-source checks passed; final receipts+verification.json written. No frozen manifest changes.

Accident task: rechecked primary ACCIDENT publisher/Kaggle terms (CC BY-NC-SA4.0), TADS author README (Baidu only, standalone terms not verified), NJIT AccidentDetection README (public Drive, no explicit footage licence verified), TU-DAT author repository and publication (public Drive, noncommercial research permitted with citation). Downloading200 additional source-distinct REAL ACCIDENT files (40/type, <=16MiB each), excluding all100 previously acquired source IDs, into data/external/accident_benchmark_extra/. Selected ZIP members only, no full17GB ZIP and no synthetic clips. Archive member CRC+SHA receipts required. TU-DAT public thumbnail camera screening is under data/external/tu_dat_public/; no event labels assigned. No TADS/NJIT video download while permission/usable-camera scope remains unverified. New-accident dedup report will cover every TAD video, frozen road-accident-test187 windows, prior consumed references and still sequences. No labels/splits/training/scoring.


### 19 October 2026, 22:37 IST — Codex: accident acquisition transfers complete; screening running

accident_benchmark_extra: phase=complete, videos=200, receipt_payload_bytes=535399791, errors=[]; tu_dat_public: phase=complete, videos=29, receipt_payload_bytes=517587682, errors=[]. ACCIDENT ZIP-selected members passed CRC32 and SHA256; TU-DAT public listing sizes and local SHA256 retained. audit_new_accidents.py is recomputing media digests and CPU-only sparse frame hashes. No labels/splits/training/scoring. All Claude-owned paths remain read-only or untouched. No media admitted to any training/test manifest.


<!-- codex-new-accident-complete-20261019 -->
### 19 October 2026, 22:50 IST — Codex: extra2 recovery and additional accident data complete

Data-only task finished. Extra2:268/268 original payloads,249 accepted (200 Normal,49 Abuse),19 frozen-lookalike quarantined (18 Normal,1 Abuse),0 errors. Only40 previously failed/missing items retried;228 prior completed items preserved. Pinned revision8d783bb55269300114f9773a3c068b48a4940e4a. Final accepted/quarantined receipts+independent upstream SHA256/size verification complete; phase complete. No accepted payloads/sidecars overwritten.

| Dataset | Acquired videos | Clean screen candidates | Excluded / withheld | Receipt payload bytes |
|---|---:|---:|---:|---:|
| accident_benchmark_extra | 200 | 181 | 19 | 535,399,791 |
| tu_dat_public | 29 | 16 | 13 | 517,587,682 |

All new receipt file sizes/SHA256 freshly verified. ACCIDENT selected ZIP members also passed CRC32; no full17GB ZIP fallback. ACCIDENT metadata/terms copied to new raw folder; original100 source IDs excluded before transfer. TU-DAT selected bounded public author-linked MOVs after CCTV-like thumbnail review; custom noncommercial research terms retained. Receipts in data/external/<dataset>/receipt.json and verification.json. New footage payload total 1,052,987,473 bytes including metadata/terms.

CPU duplicate audit: all404 TAD originals,187 frozen road-accident-test windows /39 groups, 795 total prior/test videos and1282 consumed DETRAC/OTA images. Fresh whole-file SHA256 on video references; prior image digests also rechecked. New-vs-new included. aHash<=8 AND pHash<=12 sampled matches, including weak hits, conservatively withheld. Exact groups:0; perceptual candidate pairs:6; CADP source-ID hits:0. Final totals:197 clean screen candidates,32 excluded; 9 overlap/ID exclusions, 23 camera/quality exclusions (categories may overlap). Codex visually reviewed three timed camera views per video. These are camera observations ONLY, no accident/event ground-truth labels. Static backgrounds can cause false matches; no-hit does not prove recording/model-training independence. CADP pixels unavailable. Reviewed samples may miss camera changes or brief overlaps. Unknown pretrained model lineage stays unknown.

Full evidence: work/tad_review/new-accident-dedup.json; dispositions+reasons: new-accident-disposition.csv; exact full clean/excluded filename lists: new-accident-clean.txt and new-accident-excluded.txt; human summary: new-accident-summary.md; camera notes/sheets: new-accident-camera-review.json and new-accident-camera-sheets.json. These are acquisition screens, NOT training/test manifests. Claude must review event intervals/source grouping before any future use; do not add to or refreeze existing test. No labels/splits/training/scoring by Codex.

Source research: work/tad_review/source_research/new-accident-sources.md. ACCIDENT CC BY-NC-SA4.0 and TU-DAT noncommercial research terms verified on primary publisher pages. TADS Baidu payload/terms unverified; NJIT public listing but footage reuse terms unverified: no videos acquired from either. CADP dead link; dashcam-only collections/gated sources skipped. No form submitted or access gate bypassed.

Read-only input digests (unchanged throughout audit):
- `data/evaluation/road-accident-test.json`: `73bdda2ccf0603668001d8c7a443de1b0652b123bd804ffaee6c833e41891928`
- `DATASET_PLAN.md`: `ff302a454e656da4fa7bc23b04cf9f45ebe38c0c564f36b5375bd1ace0f3715e`

Supplement: black-border active-picture queries (319 cropped frames from28 new videos) found0 extra candidate pairs. Camera/media screen includes15 videos with failed requested tail/camera reads despite valid transfer hashes. They are withheld pending frame-count/seek/codec/padding review, not silently called complete usable media. Full-video decoding was not performed and no repair attempted.

Temporary keep-awake requests active during acquisition/audit and released on helper exit. All download/audit writers finished; no duplicate runner. No edits to edge/, dashboard/, tests/, data/training/, data/evaluation/, work/ucf_fight/ or work/tad_accident/. No training process started/stopped, model inference, camera/dash changes or thresholds changed. Source media preserved, including excluded files.

Final handover consistency check passed: clean/excluded text lists, CSV and JSON cover all229 videos exactly once (197/32), all consumed-video reference groups have no missing entries,404 TAD refs and187 frozen windows accounted for. Both frozen fight and accident manifests retain their recorded SHA256. Extra2 phase remains complete. Audit: work/tad_review/new-accident-completion-verification.json. No new source/model work.


### 19 October 2026, 22:56 IST — Codex: data-only decode/timeline/grouping request started

Read CODEX_WORKLOG and latest CLAUDE_WORKLOG. New outputs only under work/tad_review/. Plan: full sequential decode+codec/end-seek checks for15 tail-read warnings,48-frame timestamped sheets for197 prior no-hit camera candidates plus any decode-usable additions (prior quality/overlap cautions remain), all249 accepted extra2 sheets with original timed UCA captions, and background/camera grouping HINTS. No anomaly labels, project split assignments, training/scoring or edits to protected paths. Temporary keep-awake requested during helper execution. Original media/receipts and previous screening decisions preserved.

19 October 2026 22:58 IST — Step1 started: full sequential decode of15 prior camera/tail-read failures; codec/header/actual count, PTS and independent near-end seek checks. Per-source decoder stderr retained. No repair/re-encode.

19 October 2026 22:59 IST — Step1 complete: 15/15 usable decoded sequences for review; 0 unusable. See new-accident-decode-check.json and per-source stderr/first-last previews. Previous exclusion decisions unchanged.

19 October 2026 22:59 IST — Step 2 started: 212 accident sources;48 timestamped source frames/sheet,1280px width; source hashes verified and metadata/decoder fallback retained. Originals unchanged.

Extra2 caption preflight:249 accepted media IDs matched to pinned selection manifest;2140 original sentence/time pairs structurally checked and preserved. Publisher-duration timing warnings:0. Detailed source check: work/tad_review/extra2-caption-source-check.json. No event labels assigned.

19 October 2026 23:18 IST — Step 2 finished: 212/212 accident sheets, 10176 frame tiles, errors=0. Index: work/tad_review/new_accident_timelines/index.json. UCA timed caption segments retained for extra2 only. No event labels/split roles assigned.

19 October 2026 23:18 IST — Step 3 started: 249 extra2 sources;48 timestamped source frames/sheet,1280px width; source hashes verified and metadata/decoder fallback retained. Originals unchanged.

19 October 2026 23:20 IST — Step 3 finished: 249/249 extra2 sheets, 11952 frame tiles, errors=0. Index: work/tad_review/extra2_timelines/index.json. UCA timed caption segments retained for extra2 only. No event labels/split roles assigned.

20 October 2026 13:54 IST — Step4 started: median backgrounds/camera aHash+pHash hints across all229 newly acquired accident videos. No definitive source-group or split assignments.

20 October 2026 13:54 IST — Step4 finished: 229/229 background fingerprints, 44 camera-similarity pairs, 10 multi-video HINT components, 0 errors. See new-accident-groups.json; no definitive recording groups/splits assigned.

20 October 2026 (client date) — Final review-material verification started: every source and sheet/background SHA256,48 timestamp tiles,dimensions,full index coverage and exact original UCA caption/time preservation. No protected source/test files opened.


<!-- codex-review-material-complete-20261020 -->
### 20 October 2026 (client date) — Codex: decode checks and48-frame review material complete

All originals preserved. No anomaly labels, project groups/splits, model training or scoring. Protected application/training/evaluation paths were not changed.

- Targeted full decode: 15/15 usable decoded sequences; 0 unusable. Nine container frame-count mismatches; native header-end seeking failed for all15. Use sequential frame PTS/count; decoder diagnostics retained. This proves review usability of returned content, not completeness of the original event/source tail.
- Accident sheets: 212 =197 prior candidates +15 decode-usable additions;48 timestamped frames each. Previous separate quality/overlap cautions remain; `new-accident-clean.txt` and prior screening decisions were NOT rewritten.
- Accepted extra2: 249 sheets;48 timestamped frames each; all2140 original timed UCA caption segments retained verbatim. No quarantined videos included. Captions are unverified publisher annotations, not assigned project labels.
- Background hints:229 videos;44 similarity pairs;10 multi-video hint components and181 singletons. These are unverified camera/background hints, NOT source-group or split assignments.

Outputs: work/tad_review/REVIEW_MATERIAL_SUMMARY.md; new-accident-decode-check.json; new_accident_timelines/index.json (+index.md/per-video.md); extra2_timelines/index.json (+index.md/per-video.md with all2140 timed UCA captions); new-accident-groups.json. Detailed verification: review-material-verification.json. Warning records:9 (repeated sample indices and/or unchanged publisher timing discrepancies; see JSON). Previous197-clean/32-withheld screening report/list unchanged. No protected files opened by these helpers. Sources stayed under data/external; outputs under work/tad_review and append-only documentation. No downloaded executable installed/run, no network acquisition. Keep-awake held during helpers then released. Machine-observed UTC artifact timestamps retained; human-facing completion date follows the supplied20 October client date.

20 October2026 (client date) — Background-hint QA refinement: initial44 median/hash pairs included clearly different road geometry. Added explicit spatial edge agreement>=0.60 and gray correlation>=0.80; now1 higher-priority candidate pair/1 hint component. All43 weak leads preserved separately, not silently discarded or declared independent. No source groups/splits or event labels assigned. Previous44-pair/10-component counts were the initial broad pass, superseded for prioritised hints.


###20 October2026 — Codex: new data-only street negative acquisition and appendix

Read latest CODEX/CLAUDE logs and ADDITIONAL_DATASETS_20261019. Step1 confirmed:229 new accident video backgrounds checked;1 higher-priority pair/component,43 weak hash-only leads retained, no definitive source groups or split roles. Step2 researching public fixed-camera pedestrian/crossing footage; MOT17/20 official author archive provides CC BY-NC-SA3.0 original sequence MP4s. Moving-camera and indoor sequences excluded. Original tracking descriptions are retrieval cues, NOT assigned accident/fight-negative labels. Step3 appendix will separate recorded actual use from plans/downloads/unknown inherited model exposures. No protected code/data paths edited; frozen test media will be opened read-only solely for requested dedup. Network granted for this turn.

20 October2026 — Acquisition pass completed for publisher raw MOT17/20/TUD pedestrian candidates; per-source receipts/terms/SHA256 under new data/external/<name> folders. Errors, if any, in receipt.json; fixed-camera and incident-free suitability not asserted until visual screening, no labels assigned.

20 October2026 — Street candidate screening started:10 acquired raw videos,48-frame timestamped candidate sheets, all required cross-dataset reference hashes and sparse aHash+pHash checks. Frozen files opened READ ONLY solely for overlap checking.

20 October2026 — Street overlap pass complete: 10 candidates,6 no-hit,4 withheld; all404 TAD originals, both frozen tests,268 extra2 accepted/quarantine originals,229 new accident videos and consumed references included. See street-negatives-dedup.json; visual suitability pending, no labels/splits/training/scoring.


### 20 October 2026 — Codex data-only street pedestrian review and appendix complete

- Confirmed/refined new-accident camera hints:229 videos,1 higher-priority pair/component,43 weak leads retained,227 singletons. Updated old review summary/verification metadata to supersede initial44-pair broad pass. Hints only; no project groups assigned.
- Downloaded10 author-hosted raw MOT17/MOT20/TUD MP4s,208,748,470 bytes,three new collections under data/external/mot17_street_pedestrians, mot20_street_pedestrians and mot15_tud_pedestrians. CC BY-NC-SA3.0 terms and attribution retained; original-source conditions still apply. Per-source original/accepted/withheld receipts include SHA256.
- Cross-screened against1,367 reference video paths,all404 TAD originals,187 accident-test windows,59 fight-test windows,268 extra2,229 new-accident videos,consumed video sources and1,282 consumed DETRAC/OTA stills. Fresh source SHA checks and cached/recomputed aHash+pHash; thresholds a<=8,p<=12, low-texture omitted. No hit is not proof of independence. Both frozen manifest digests unchanged.
- Four similarity-withheld videos: MOT17-03/04 and MOT20-06/08 (matching pairs). Also withheld MOT17-09 for uncertain sheltered-arcade outdoor suitability. Originals preserved; withheld entries excluded from accepted index.
- Five accepted UNLABELLED review candidates: MOT17-08,MOT20-04,TUD-Campus,TUD-Stadtmitte,TUD-Crossing. Five1280-wide48-frame sheets,240timestamped tiles,index.json/index.md in work/tad_review/street_negatives_timelines/. RawSHA and sheetSHA/dimensions/sample counts verified. Sparse visual review does not certify incident absence. Lying-on-road negative remains unverified/missing. No labels/splits/model inference/training/scoring; no protected files edited. Keep-awake held during acquisition/screening/final verification and released afterward.
- DATA_APPENDIX.md written under work/tad_review: actual logged training roles versus downloads/plans, counts by units, provenance/licence unknowns and dedup limits; concurrent Claude street retraining recorded as started, not claimed completed. Evidence snapshot data-appendix-evidence.json. Reports street-negatives-dedup.json,street-negative-scene-review.json,street-negative-final-verification.json.

20 October2026 — Add-on extra3 acquisition started: 143 remaining Abuse/Robbery sources,2868006998 expected bytes; existing/consumed/all current frozen source IDs excluded. Raw payloads held in pending screening; no labels/splits/training/scoring.

20 October2026 — Add-on A: verified anonymous SCVD publisher v3 ZIP and CC BY-NC-SA4.0 metadata; selecting 357 base converted Violence/Normal AVIs only. Not SCFD; overlap and indoor filtering pending. No project labels/splits.

20 October2026 — Add-on C: Started 500 new sources;1377 verified cached references,737 fresh references. Four current frozen test/context manifests included read-only. No models.

20 October2026 — Add-on acquisitions complete:143 remaining UCF Robbery MP4s (2,868,006,998 bytes),zero remaining Abuse after prior batches/exclusions;357 SCVD base Violence/Normal AVIs (270,034,958 bytes),all selected ZIP CRC/size checks passed. Research decisions/licences in work/tad_review/source_research/ADDON_FIGHT_SOURCES_20261020.md. No RWF/SCFD/RLVS test use. Extra3 screen includes the newly frozen street-accident/context test variants read-only. Initial helper stopped on textual origin metadata; fixed only own helper's string/dict handling before resuming; no media/labels/splits modified.

20 October2026 — Add-on C screen complete:500 targets vs2,114 reference video paths,404 TAD originals and1,282 consumed stills. No-hit review pool:UCF93,SCVD87;withheld:UCF50,SCVD270. Sheet rendering ongoing. Spot-checked SCVD n001 and UCF Robbery00148-frame sheets:timestamps/readability good;both show indoor scenes, confirming that acquisition categories are NOT street-only selection. Camera/scene/event review remains pending; no incident labels assigned. No-hit does not prove independence.

20 October2026 — Add-on C: Completed {"phase": "complete", "downloaded": 500, "no_hit_review": 180, "withheld": 320, "sheets": 500, "tiles": 24000, "errors": [], "by_dataset": {"ucf_crime_extra3": {"downloaded": 143, "no_hit": 93, "withheld": 50}, "scvd_public_v3": {"downloaded": 357, "no_hit": 87, "withheld": 270}}, "uca_caption_segments": 1083, "frozen_manifests_unchanged": true}


### 20 October2026 — Codex add-on A/B/C complete (data only)

Downloaded500 videos:143 remaining pinned UCF Robbery MP4s (2,868,006,998 bytes),zero remaining Abuse;357 SCVD v3 base converted Violence/Normal AVIs (270,034,958 bytes). SCVD publisher CC BY-NC-SA4.0 metadata retained; original rights conditions apply. UCF original/source usage terms remain; mirror is not independent footage licence. No RWF/SCFD/RLVS test use.

Dedup: 2114 reference videos,404 TAD originals,1282 consumed stills; includes old extra/extra2,new accidents,SCFD and four current frozen test/context manifests. SHA plus aHash<=8 AND pHash<=12;48..512 target frames with crop variants; any hit withheld, including weak/new-new backgrounds. No-hit is not proof of independence.

| Dataset | Downloaded | No-hit unlabelled review | Withheld |
|---|---:|---:|---:|
| ucf_crime_extra3 | 143 | 93 | 50 |
| scvd_public_v3 | 357 | 87 | 270 |

All500 sources have48 timestamped review tiles (24,000 total),1280px sheets;accepted-only index work/tad_review/extra3_timelines/index.json;withheld separate quarantined-index.json;all-index.json includes every source and cautions. 1083 UCA caption segments with original times/text verified verbatim. SHA256 of every original,sheet,background freshly rechecked. UCF143 pinned LFS SHA verified;SCVD357 selected ZIP CRC/size verified. Frozen manifests unchanged. Zero sheet errors.

No incident labels/splits/model training/scoring,source repairs or app changes; protected folders unchanged by Codex. Scene/camera suitability and event timing remain for Claude review; SCVD can include indoor scenes, Robbery does not mean fight. Originals remain under screening with explicit accepted/quarantined receipts, never automatically approved training data. Keep-awake held through helper completion/released afterward. Research/licence/skip table:work/tad_review/source_research/ADDON_FIGHT_SOURCES_20261020.md. Reports:extra3-dedup-report.json,extra3-summary.json,extra3-final-verification.json.

20 October2026 — Negatives2 data-only started after reading latest CODEX/CLAUDE logs. Research:AAU RainSnow archive is sparse image samples,not continuous video;HVSD official direct/API downloads403;UCSD highway author site unavailable. Verified CC BY4.0 Zenodo UHD static-traffic, Lisbon traffic-evaluation and Thika Superhighway releases; selected3+8+2 original videos. MEVA author CC BY4.0 and camera CSV confirm outdoor/fixed EO G506/G328; public annotations provide sitting retrieval cues for2 source clips from different dates/cameras. No new incident labels/splits. Discovery limited to177 publisher annotation files across the public tree;12 sitting cues found; lying/crouching not verified. Old range transfer hit repeated HTTP errors; stopped only own runner via execution session Ctrl-C,lock prevented a duplicate attempt. Sequential streaming reuses verified cached prefix/partials; original publishers' MD5 checked before acceptance. Download receipts pending completion. Keep-awake held in each active own helper. No protected application/training paths edited.


## Final acquisition wrap-up — 21 October 2026

| Collection | Downloaded | Accepted for unlabelled review | Withheld | Licence / rights |
|---|---:|---:|---:|---|
| ucf_crime_extra3 | 143 | 93 | 50 | Original UCF/source conditions; blanket footage licence unverified |
| scvd_public_v3 | 357 | 87 | 270 | Publisher CC BY-NC-SA4.0; original-source rights retained |
| uhd_static_traffic | 3 | 3 | 0 | CC BY4.0; retain original author attribution/terms |
| lisbon_traffic_controls | 8 | 5 | 3 | CC BY4.0; retain original author attribution/terms |
| thika_highway_controls | 2 | 0 | 2 | CC BY4.0; retain original author attribution/terms |
| meva_outdoor_rest | 2 | 0 | 2 | CC BY4.0; retain original author attribution/terms |
| mot15_waiting_controls | 1 | 1 | 0 | CC BY-NC-SA3.0, retain original-source conditions |

Extra3+SCVD:500 downloaded,180 review candidates,320 withheld;50048-frame sheets and1,083 original timed UCA captions. Negatives2:16 downloaded (2,720,631,787 bytes),9 review candidates,7 withheld;1448-frame sheets/672 tiles;two MEVA sources lack reliable sampled timestamps. Four sources have decoder/timestamp concerns (Thika B/G and two MEVA); concerns overlap perceptual exclusions, so do not sum reasons as independent files. Original16 SHA256 verified;13 publisher MD5 values rechecked; all acquisition receipts complete. No further download started during wrap-up.

Negatives2 dedup:2,614 reference video paths,404 TAD originals,1,282 consumed stills,including all four frozen test/context manifests,old extra/extra2/extra3,SCVD,MOT/TUD and new accident footage. SHA plus dual64-bit aHash<=8 AND pHash<=12. Every hit withheld; sparse no-hit is not proof of independence or incident absence. No reference coverage missing/changed; frozen manifest hashes unchanged. Two MEVA timestamp failures cannot receive perceptual clearance; SHA checked and they remain withheld. Thika source bytes match publisher hashes but seeking produced decoder warnings; source defect versus decoder limitation unknown. No repair/re-encode attempted.

Not established/found:verified usable person lying/crouching on a road/pavement;verified usable sitting footage with reliable sampled timestamps;continuous rain-video coverage;cleared highway hard negatives (the two downloaded highway sources are withheld). Night-timestamp traffic footage was acquired,but no full-clip accident/fight-absence label is asserted. Camera stability,ordinary activity and event absence still require human review. AAU RainSnow public archive contained sparse image samples,not video;HVSD retrieval403 and original UCSD highway endpoint unavailable.

Accepted/withheld/quarantined receipts are beside each new dataset; originals and earlier acquisition receipts preserved. Final outputs:work/tad_review/negatives2_timelines/index.json,index.md,quarantined-index.json,all-index.json;negatives2-dedup-report.json;negatives2-summary.json;negatives2-final-verification.json;source_research/NEGATIVES2_SOURCES.md. No new incident labels,project splits,training,scoring or Claude-owned file edits. Bounded media workers joined;temporary keep-awake released in finally; final process audit recorded separately.

Final cleanup audit (2026-10-21): no owned negatives2 download/review/keep-awake helper remains. Existing Claude dashboard and unittest processes were identified and left untouched. Audit: work/tad_review/negatives2-cleanup.json.

21 October 2026 — Weapon data-only task started after negatives2 wrap/cleanup was logged. Read latest Codex/Claude logs. Researched primary author sources, pinned GitHub/Hugging Face revisions and publisher licences. Acquiring Seville staged CCTV VOC archive, Zenodo Dangerous Items VOC archive, Simuletic synthetic YOLO samples, one inert academic YOLO26n checkpoint and three original SCVD v3 Weaponized replay candidates. No downloaded code/weights executed; no labels, splits, training, scoring or Claude-owned writes. Existing/frozen media are read-only dedup references only. Temporary keep-awake held only inside own helpers and released in finally.

### 21 October 2026 — Weapon data research/acquisition/audit complete (data only)

| Collection | Images | Videos | No-hit structurally valid review candidates | Withheld |
|---|---:|---:|---:|---:|
| weapon_dangerous_items | 4000 | 0 | 0 | 4000 |
| weapon_scvd_replay | 0 | 3 | 3 | 0 |
| weapon_simuletic | 141 | 0 | 139 | 2 |
| weapon_us_mock_attack | 5149 | 0 | 5134 | 15 |
| weapon_yolo26n_research | 0 | 0 | 0 | 0 |

Reference coverage: **13496 fresh-SHA media paths; 242814 perceptual descriptors; 0 decode gaps**. Frozen manifest hashes unchanged. Cross-new-source possible matches: 0; exact duplicate groups inside new holdings: 167. Internal repeats are audit hints, not independent recordings or new project groups.

Dangerous Items **all 4,000 images withheld for unresolved underlying rights** after the visual sample showed stock watermarks and product close-ups. Its publisher CC BY metadata does not establish ownership of every constituent image. The original archive remains for provenance; do not train or redistribute it without resolving this.

The inert checkpoint was compared by SHA with 29 existing weight files: 0 exact matches. This does not identify training exposure; none of the weights were deserialised or scored.

Original annotation structure (full dataset):
- weapon_dangerous_items: 4000/4000 image/annotation pairs; 4379 boxes; 0 empty files; 0 structural issue records; publisher classes/IDs {'Machete': 879, 'Knife': 880, 'Baseball Bat': 872, 'Rifle': 875, 'Gun': 873}. See annotation-audit.json for affected files. Original labels retained unchanged; no semantic accuracy certified.
- weapon_simuletic: 141/141 image/annotation pairs; 269 boxes; 0 empty files; 0 structural issue records; publisher classes/IDs {'0': 139, '1': 130}. See annotation-audit.json for affected files. Original labels retained unchanged; no semantic accuracy certified.
- weapon_us_mock_attack: 5149/5149 image/annotation pairs; 2721 boxes; 3615 empty files; 0 structural issue records; publisher classes/IDs {'Handgun': 1714, 'Short_rifle': 797, 'Knife': 210}. See annotation-audit.json for affected files. Original labels retained unchanged; no semantic accuracy certified.

Downloaded **9,290 images, three short original AVI examples and one inert detector checkpoint**. Final per-file SHA receipts, extracted-member inventories, pinned metadata and full audit are in the source folders and `weapon_metadata/`. The video examples have 48-frame timestamped sheets in `weapon_metadata/replay_sheets_verified/`. No operational feature was installed.

Research: work/tad_review/source_research/WEAPON_SOURCES_20261021.md. No Claude-owned edits; no project labels/splits/training/scoring; no models loaded. Original source receipts preserved and final accepted/withheld/quarantined receipts written. Temporary own keep-awake released; final process audit follows.

21 October 2026 final weapon cleanup: no owned download/audit/keep-awake process remains; Claude Streamlit dashboard preserved. Added dated handoff section-11 note and data appendix entry. Dangerous Items ranking/recommendation corrected after visual rights concern; all 4,000 withheld. Initial review-sheet relative-path failure left two own unreceipted artifacts; those exact temporary outputs were removed and three complete receipted sheets regenerated in replay_sheets_verified/. No source media changed.

## 21 October 2026 — Codex dashboard takeover

Gowri explicitly transferred dashboard ownership from Claude. Read final HANDOVER and subsequent weapon/demo entries in CLAUDE_WORKLOG.md and CLAUDE_HANDOFF.md. Backed up full dashboard/, shared/ and tests/ before edits to backups/codex-dashboard-20261021T160918Z, with backup SHA manifest. Saved hashes of 220 protected model/threshold/report/edge/demo/evaluation files. Goal: simple front screen, details on demand, passive demo playback with verified expected alarm times. No training, model scoring, thresholds or model changes authorised. Latest weapon and demo findings supersede the earlier final handover.

## 22 October 2026 — Dashboard takeover finished and verified

Backups: backups/codex-dashboard-20261021T160918Z/ contains pre-edit dashboard/, shared/ and tests/, SHA manifests and the protected-file baseline. Presentation now has Live monitor / Alerts / Demo mode / Details; the front screen identifies live sources, pending alerts and offline-vs-live model status. Per-model P/R/F1, TP/FP/TN/FN, validation and test counts, test reuse (fight 3 / traffic accident 6 / street accident 4), known limits and experimental possible-weapon validation details remain on demand. Existing alert GIFs and matching retained score traces display without inferring unavailable history.

Demo mode reads the five verified DEMO_VIDEOS files and existing completed replay traces only. It does not invoke a detector or raise a new alarm. Expected accident alarm is ~1.3 s on the player; wrong-way ~13.5 s player time corresponds to original camera clock 15.73 s via the existing sidecar. Normal clips expect no alarm. Weapon example remains experimental/no alarm, with observed false-box notes. Its AVI has a separate hashed H.264 browser viewing copy in storage/dashboard_demo_previews/; originals are unchanged.

Retained Claude's final presentation refinements (live-source summary, capture-clock mapping, rule-index charts and eight new dashboard/demo regression tests). Browser checked Live monitor, Alerts (local evidence hash + actual saved trace), Demo mode (playback control + saved expected time/chart) and Details expanders. No cameras or model inference started during verification.

Full suite: 274 tests PASS; work/dashboard-takeover/full-suite-20261022-canonical-temp.log. Initial default-TEMP run had five pre-existing Windows short-name/long-name path alias failures (SHREEG~1 versus Shree Gowri) in temporary test fixtures; rerun used TEMP/TMP only for the child command, set to the canonical project-local work/dashboard-takeover/test-temp/. No source workaround or global environment change.

Protected fingerprint check: 220 files checked, zero changed/missing, including edge source, model weights, thresholds/reports, frozen manifests and demo media. No training, dataset relabelling, rescoring, model selection or threshold changes. Source change list and final verification are in work/dashboard-takeover/completion.json. Dashboard remains available on http://localhost:8501/.

## 22 October 2026 — New rule-demo task (Codex-owned new files only)
Backed up edge/, tests/, DEMO_VIDEOS/ to backups/codex-demo-rules-20261022T044940Z, per-file SHA256 recorded before edits. All 220 protected baseline files match. Ownership: only new edge/rules_*.py, tests/test_rules_*.py, work/demo_rules/, new DEMO_VIDEOS content and README additions; dashboard/shared remain Claude-owned. No retraining, no frozen-test scoring, no changes to existing models/thresholds. Demo inference is explicitly authorised; failed pairs and unrelated-clip checks will be reported, never converted into accuracy claims. Order: own-model fight, zone, stopped vehicle, pose fall, crowd motion, weak mugging heuristic.

22 October 2026 — Step1 own-model fight demo: pinned run20261020T090129666898Z, hash verified, unchanged0.50 threshold; causal2s/16frame preprocessing,0.5s score cadence,two high samples confirm. Inferred only consumed development clips: [('street-fight-incident', [12.5]), ('street-fight-normal', []), ('street-accident-normal', []), ('street-mugging-normal', [])]. Reports work/demo_rules/fight-summary.json; no frozen test read/scored, no model changes.

22 October 2026 — Step2 restricted_zone initial demo checks: pair_passed=True; [('street-restricted_zone-incident', [29.8, 32.6, 34.8, 37.4, 38.4, 40.8, 49.8]), ('street-restricted_zone-normal', []), ('street-mugging-normal', []), ('extra-TUD-Crossing', [1.0, 1.2, 1.8, 3.0, 4.4])]. Default new-rule configuration; no original policy/model/threshold edits. Extra checks are development probes, not labelled held-out accuracy tests.

22 October 2026 — Step3 stopped_vehicle initial demo checks: pair_passed=False; [('street-stopped_vehicle-incident', []), ('street-stopped_vehicle-normal', []), ('street-accident-normal', []), ('street-wrong_way-normal', [])]. Default new-rule configuration; no original policy/model/threshold edits. Extra checks are development probes, not labelled held-out accuracy tests.

22 October 2026 — Step4 fall initial demo checks: pair_passed=False; [('street-fall-incident', []), ('street-fall-normal', []), ('street-fight-normal', []), ('extra-TUD-Crossing', [])]. Default new-rule configuration; no original policy/model/threshold edits. Extra checks are development probes, not labelled held-out accuracy tests.

22 October 2026 — Step5 crowd_risk initial demo checks: pair_passed=False; [('street-crowd_risk-incident', []), ('street-crowd_risk-normal', []), ('street-fight-normal', []), ('extra-MOT17-08', [])]. Default new-rule configuration; no original policy/model/threshold edits. Extra checks are development probes, not labelled held-out accuracy tests.

22 October 2026 — Step6 mugging initial demo checks: pair_passed=False; [('street-mugging-incident', []), ('street-mugging-normal', []), ('street-fight-normal', []), ('extra-TUD-Crossing', [])]. Default new-rule configuration; no original policy/model/threshold edits. Extra checks are development probes, not labelled held-out accuracy tests.

22 October 2026 — Bounded revision2, chosen from initial demo-pair diagnostics only: fall upright uses reliable torso angle +20px body height (removes box-width arm-spread rejection); crowd sudden-motion ratio1.5 instead of initial2.0, same0.4s dwell/count/density; stopped-video same8s timer, fixed far-road ROI [.25,.18,.95,.75] for both incident and comparison; mugging uses1280px inference to probe tiny-person recall. Original detector confidence, tracker settings, weights and all existing thresholds unchanged. Initial reports preserved. Controls are not used to choose changes; report every response.

22 October 2026 — Revision2 stopped_vehicle: [('street-stopped_vehicle-incident', []), ('street-stopped_vehicle-normal', []), ('street-accident-normal', []), ('street-wrong_way-normal', [8.0])]; pair_passed=False. No held-out accuracy metric computed.

22 October 2026 — Revision2 fall: [('street-fall-incident', [17.2]), ('street-fall-normal', []), ('street-fight-normal', []), ('extra-TUD-Crossing', [])]; pair_passed=True. No held-out accuracy metric computed.

22 October 2026 — Revision2 crowd_risk: [('street-crowd_risk-incident', [4.2]), ('street-crowd_risk-normal', []), ('street-fight-normal', []), ('extra-MOT17-08', [])]; pair_passed=True. No held-out accuracy metric computed.

22 October 2026 — Revision2 mugging: [('street-mugging-incident', []), ('street-mugging-normal', []), ('street-fight-normal', []), ('extra-TUD-Crossing', [])]; pair_passed=False. No held-out accuracy metric computed.

## 22 October 2026 — Rule-demo task completed; UI wiring handed to Claude

Implemented only new `edge/rules_demo.py`, `rules_extract.py`, `rules_fight.py`, `rules_runner.py`, `rules_status.py`, new `tests/test_rules_*.py`, task work files and new demo content. The original edge sources, old tests, models/thresholds/reports, original demo verification/media and frozen evaluation sources remain untouched. No dashboard/shared edits by Codex; concurrent sound/chart work remains Claude's.

Packaged **four qualifying incident + quiet-normal pairs (eight byte-identical source MP4s)** in `DEMO_VIDEOS/OWN_MODEL_fight/`, `RULES_restricted_zone/`, `RULES_fall/`, `RULES_crowd_risk/`. New manifest `DEMO_VIDEOS/RULES_DEMOS.json` records actual source/code/trace SHA-256, model settings, full alarm times, both extra development controls for each method, and all six statuses. First alarms: own-model fight **12.5 s**, virtual zone **29.8 s**, pose fall **17.2 s**, possible group/crowd surge **4.2 s**, all player time. Own-model run20261020T090129666898Z remains at0.50, two consecutive high samples. All four normal comparisons and both extra controls for fight/fall/crowd remained quiet. Zone's TUD crossing control alarms because people enter the same declared polygon; no actual permission/restriction claim.

**Two failed methods excluded from the demo pack:** stopped vehicle still misses the low-resolution target after the fixed-ROI probe; wrong-way-normal traffic control alarms at8.0 s. Weak approach/close-motion/flee mugging misses bag snatching after the1280px probe. No substitutes were relabelled as successful. Initial attempts and bounded revision results retained. No new accuracy/P/R/F1 measurement or threshold change to any existing method. Every rule output says "rule-based, demo-tuned, not measured"; crowd is group movement, not stampede probability, and zone is a virtual boundary demonstration.

Visually reviewed actual candidate moments: people are visible within the drawn zone, the fallen person is visible on the staged outdoor crossing, and moving/brawling people are visible in the group-motion source. `qualifying-event-review.jpg` records the frames with numeric detections. Then **freshly replayed all eight exact packaged files**, without using the frozen tests: all alarm times match `pack_verification/summary.json`. Saved trace helper rejects changed sources, traces, code, inconsistent expected times and unqualified/failed cases. No existing database writes or audio dispatch by these modules.

Added16 unit tests for numeric temporal rules, unchanged fight threshold/warmup, source/trace/code guards, recorded-player timing, stable event IDs, excluded cases and honest readiness labels. **Full suite298 PASS**,24.638s; `work/demo_rules/full-suite.log`. TEMP/TMP changed only in child shell to canonical project-local `test-temp/` for the known short-path fixture issue. **Protected check220, changed0, missing0**; original backed-up source files also unchanged except authorised README addition. `work/demo_rules/completion.json` records source hashes/counts. Inference and test helper sessions completed; no own helper left running. No downloads, training, frozen-test scoring, model replacement or existing threshold changes.

README updated with expected player times, limitations, failed pairs and replay commands. **Claude wiring handover:** `work/demo_rules/HANDOVER.md`. Import `demo_rule_status()` from `edge.rules_status` for a separate readiness table, `run_case()` / `playback_alerts()` from `edge.rules_runner` for saved numeric traces and stable recorded-demo alarm IDs. Feed actual player time to the saved adapter; latch sound only on actual recorded `alarm` events, deduplicate silenced IDs per playback session, and label playback as recorded demo. New opt-in rules are not automatically wired into the current live camera/dashboard pipeline. Existing original accident/wrong-way demo pack remains separately verified and unchanged.


## 22 October 2026 — Denser crowd demo refresh and street-handgun search complete

Gowri requested better source footage with the existing group-motion rule. Ownership retained: no dashboard/shared/source/model/threshold edits; all helpers/results under work/demo_rules/, permitted DEMO_VIDEOS edits and this required log. Backed up previous new-pack manifest, README, crowd files and handover under work/demo_rules/clip_refresh/before/ before replacing anything. Old numeric traces and initial verification retained unchanged for audit.

**Crowd search:** ran the unchanged crowd rule at640px/5fps over14 complete existing sequences: five MOT20 outdoor/street, four MOT17 street, three TUD, PETS09-S2L1 and UHD Sc4 traffic. Full results: clip_refresh/crowd-candidates.json; not accuracy/test scoring. Several ordinary pedestrian recordings also alarm. In particular full MOT17-08 alarms14.6/15.4s (the prior12s probe was quiet), MOT17-09 alarms5.4s, PETS09 alarms25.29/83.29/84.57s. Preserve these limitations; pair selection is demo development, not validation.

**Installed crowd pair:** full MOT20-04 dense outdoor square83.2s -> alarms11.6/36.0s; full MOT17-04-DPM calmer street35.0s -> none. Both byte-identical source copies, no speed change/crop/re-encode. Model has at most37 detected people in MOT20-04, not an actual total-person accuracy claim. Visually inspected frames around11.6/36.0s and the normal sequence; crowded square is evident. These are ordinary unlabelled MOT scenes, NOT verified panic or a stampede. `incident.mp4` means rule candidate demonstration only. Declared source rights: CC BY-NC-SA3.0/MOTChallenge plus original-source conditions, preserved licence pages and receipts. Original model/rule/track thresholds unchanged.

**Fresh packaged replay:** both exact replacement files inferred again, reproduced11.6/36.0s and quiet normal. clip_refresh/fresh-crowd-verification.json + refresh-crowd-verification.log. Current pack's8 cases source/code/trace hashes verified, six other files/traces unchanged: clip_refresh/current-pack-verification.json. RULES_DEMOS.json, final-status.json, README and HANDOVER updated. Claude must invalidate any old cached crowd video/timeline/4.2s alarm; case IDs/filenames stay the same but SHAs change. No dashboard edit or automatic restart.

**Weapon search:** checked Commons street/police CCTV, CamNuvem author README, ACF author paper/repository, firearm-action dataset, and existing SCVD/Seville source evidence. No accepted genuine street/road CCTV handgun clip with sufficiently documented reusable rights. Indoor car-wash office/lobby, bodycam, taser, staged school/campus and existing shop examples were not substituted. NYPD gas-station candidate carries a licence-review-needed notice; not downloaded/installed. See clip_refresh/WEAPON_STREET_SEARCH.md for source URLs/terms/rejection reasons.

One bounded candidate download: Commons Karachi outdoor-eatery original WebM12,336,174bytes, SHA3021be5d2d496827aedf641edf13d4be214d6d7d60ae8b99c946329bba25af9b. Commons asserts automated-CCTV public domain, camera-owner rights/provenance not independently certified. Candidate is WITHHELD: reviewed image does not clearly establish a road/street or sufficient handgun identity/visibility. Kept only under work/demo_rules/clip_refresh/weapon_candidates/ with source/licence HTML, SHA receipt, withheld receipt and32-frame review sheet. No weapon model loaded; no detection/alarm claim. Existing protected experimental shop clip unchanged.

**Dedup:** selected crowd files and the downloaded weapon candidate screened by SHA and48 sampled full/border-trim aHash<=8 AND pHash<=12, against22,789 retained reference records/252,152 descriptors, including684 fresh-SHA-checked frozen-plan/test reference media. No frozen match for any candidate. MOT17-04 has a same-camera hit to non-frozen MOT17-03; disclosed, not treated as independent evidence. Weapon candidate has no exact/perceptual hit but still fails scene/rights qualification. Frozen media read ONLY for duplicate screening, never passed to detectors. Reference cache dated21Oct with fresh checking of frozen and potential-hit references; sparse hashes do not prove exhaustive independence. All frozen manifests unchanged.

**Final checks:**16 rule/replay tests PASS; no rule/test source edits relative to earlier completion;220 protected files checked,0 changed/missing. No retraining, frozen-test scoring, model replacement, threshold changes or dashboard/shared edits. All own inference/download/audit helpers finished. Follow-up completion record: work/demo_rules/clip_refresh/completion.json. Earlier298-test full-suite result and initial completion record remain historical; this follow-up reran the16 relevant tests because only demo assets/metadata/helpers/docs changed.
