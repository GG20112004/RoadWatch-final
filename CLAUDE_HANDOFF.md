# RoadWatch — Claude Code project handoff

**Prepared: 16 October 2026, Asia/Calcutta.** This is the current handoff, based on
read-only inspection of the files, manifests, checkpoint metadata, CSV logs and
saved reports on this laptop. No training, inference, camera activation, package
installation or source-code modification was performed to prepare this document.
Six recently changed Python files passed `ast.parse`; this is syntax inspection,
not a runtime/regression test. Only this handoff and the status-document pointer
were written for the handoff request.

## 0. Read first: where the project actually stands

RoadWatch is a **working local integration prototype with weak/experimental
detection**, not a finished high-accuracy safety system. Do not report a single
overall completion percentage or project accuracy. The teammate's reported 80%
has not been independently reproduced, and the desired 90% is not achieved.

The latest user requests are:

1. Process every selected street/road video, rather than just play it.
2. Show the actual detection timeline/line graph next to that video.
3. Report detected candidates or no detection, while distinguishing missing data
   and unsupported checks from a genuinely evaluated negative.
4. Trigger a noticeable continuous alarm only at detector/rule confirmation;
   keep it latched until someone clicks Silence/Mute.
5. Use additional **road/street-only** data where useful. Keep indoor research
   diagnostics separate from claims about road performance.

**Critical interruption boundary:** new unified road-video code was written just
before this handoff, but it has **not** had an end-to-end replay, UI check or fresh
test suite. The most recent saved passing log is **242 tests / 34.359 seconds** in
`work/street-library-regression.txt`; it predates those unified-pipeline changes.
Do not treat it as verification of the current source tree.

The street-only fight training trial has **downloaded sources and a draft
23-window manifest, but no training run/checkpoint/epoch**. Three added pre-fight
negative windows explicitly still require frame review. A structural manifest
check reported ready; that does not make incomplete semantic review complete.

### Evidence labels used in this handoff

- **Verified file fact:** read from existing code/config/checkpoint metadata, or
  directly computed from local bytes during this handoff.
- **Saved verified result:** a report/log from an earlier run, with the scope
  stated. It is not a new execution, current-device demonstration or held-out
  result unless the report specifically establishes that.
- **Owner report:** a user/teammate statement, not independently measured here.
- **Pending / assumption:** explicitly unverified; do not convert it to success.

## 1. Workspace, startup and architecture

### Exact directories

**Active project root (open this folder in VS Code/Claude Code):**

```text
C:\Users\Shree Gowri\Documents\Codex\2026-10-01\hospital-surveillance-prototype-solo-project-target\outputs\road-surveillance
```

The parent folder still has the historical hospital-project name. That does not
make the road app part of the hospital implementation. Preserve the old hospital
work; do not rename/move the project as part of routine model work.

**Main verified Python executable, outside the active root:**

```text
C:\Users\Shree Gowri\Documents\Codex\2026-09-29\files-pasted-by-the-user-i\outputs\hospital-surveillance\.venv\Scripts\python.exe
```

Most project wrappers deliberately use this interpreter, irrespective of the
environment shown as activated in VS Code. There is no verified main `.venv`
inside the road root. The road-local `.venv-hads` is a separate CPU pose runtime.

Use PowerShell, quoted paths, and the invocation operator `&`:

```powershell
$roadRoot = 'C:\Users\Shree Gowri\Documents\Codex\2026-10-01\hospital-surveillance-prototype-solo-project-target\outputs\road-surveillance'
Set-Location -LiteralPath $roadRoot
$roadPython = 'C:\Users\Shree Gowri\Documents\Codex\2026-09-29\files-pasted-by-the-user-i\outputs\hospital-surveillance\.venv\Scripts\python.exe'
$env:PYTHONPATH = $roadRoot
$env:YOLO_CONFIG_DIR = Join-Path $roadRoot '.ultralytics'
$env:YOLO_AUTOINSTALL = 'false'
$env:UV_CACHE_DIR = Join-Path $roadRoot '.uv-cache'
$env:TEMP = Join-Path $roadRoot 'storage\detrac\tmp'
$env:TMP = $env:TEMP
# Ensure that this project-local temp directory exists before tests/training.
New-Item -ItemType Directory -Force -Path $env:TEMP | Out-Null
.\scripts\run_dashboard.ps1
```

Dashboard: `http://localhost:8501/`. `-Port 8502` selects another port. The launcher
inspects ownership and reuses an existing RoadWatch process; `-Restart` requests a
recognized RoadWatch restart. Never kill an unidentified process just because a
port is occupied. Some agent execution environments cannot see the same loopback
namespace/process ownership as the user's browser; a failed shell connection does
not establish that the user's dashboard is down.

### Component map

```text
Webcam / RTSP / HTTP camera                 Local MP4 / uploaded MP4
        |                                          |
edge.live_monitor.CameraHub / CameraWorker         bounded VideoZoneWorker decoder
        |                                          |
        +--------------- LiveModels ---------------+
                          |
  YOLOv8s accident | YOLO ONNX + temporal fight | YOLOv8n objects + ByteTrack
                                                   |
                                        optional YOLOv8n pose / MoveNet
                                                   |
                     scene rules / traffic rules / optional teammate CNN-LSTM
                          |
              LiveAlertGate + numeric candidate recorders
                 |                    |                   |
          browser latched siren   SQLite review       blank-canvas GIF + SHA-256
                                       |
                     local police/ambulance simulation
                                       |
                     optional local Hardhat evidence ledger
```

| Location | Responsibility |
|---|---|
| `dashboard/app.py` | Streamlit entry point; executes `command_center.py` with `runpy` |
| `dashboard/command_center.py` | Cameras, incident queue, model results, emergency simulation, evidence ledger, evaluation, progress, guided checks |
| `dashboard/camera_panel.py`, `dashboard/alarm_panel.py`, `dashboard/alarm_component/` | Camera controls/graphs and browser audio component |
| `edge/live_monitor.py` | Serialized shared model inference; independent per-camera temporal/tracking state |
| `edge/scene_tracker.py` | Class-separated ByteTrack instances and camera-local identities |
| `shared/scene_rules.py`, `shared/traffic_rules.py` | Experimental fall/zone, stationary/wrong-way/crowd rules |
| `shared/alert_policy.py` | Fresh confirmations and alert packets; independent of SQLite replay |
| `shared/live_incidents.py`, `shared/scene_events.py`, `shared/incidents.py` | Evidence rendering, candidate grouping/persistence |
| `shared/review.py`, `shared/camera_locations.py`, `shared/scene_config.py` | Reviews and camera-specific configuration |
| `edge/video_zone_check.py`, `edge/anomaly_video_check.py` | Bounded MP4 replay; artificial-zone and real accident/fight workflows kept separate |
| `edge/road_video_check.py`, `dashboard/road_video_panel.py` | **Newest, runtime-unverified** combined road replay and side-by-side graph/status |
| `shared/street_video_library.py`, `dashboard/street_video_panel.py` | Fingerprinted 16-MP4 library; current panel now calls new road controls |
| `edge/teammate_pose_model.py`, `edge/teammate_human_monitor.py` | Pinned TFjs-weight adapter, per-person pose windows, isolated MoveNet client |
| `edge/train_temporal.py`, `edge/train_detrac.py` | Offline training experiments, no automatic live installation |
| `blockchain/`, `shared/ledger.py` | Local Ethereum/Solidity evidence integrity integration; consult actual filenames under `shared` if navigating ledger helpers |
| `data/`, `artifacts/`, `storage/` | Input/reference data, model assets, saved numeric results/evidence/SQLite |
| `docs/`, `tests/`, `work/` | Feature/provenance documentation, tests, reproducibility/debug scripts and logs |

There is no verified Git repository at the active project root: the latest
`git status` attempt reported “not a git repository.” Do not assume a commit or
remote backs up these files. The vendored projects are source snapshots with
pinned commits in `third_party/source-manifest.json`, not necessarily Git clones.

## 2. Implemented features, completion limits and immediate work

| Feature | Implemented / saved verification | Remaining work |
|---|---|---|
| Multi-camera interface | Add/remove/configure multiple webcam/RTSP/HTTP sources; independent histories and tracked IDs; laptop camera opened in earlier work | Concurrent real-stream capacity, reconnect and sustained GPU/CPU/load tests |
| Person/vehicle differentiation | COCO class filtering and separate trackers; overlap displayed as context | Occlusion/identity switches remain; boxes overlapping never prove a collision |
| Accident candidates | Pretrained detector, score history, two-sample confirmation, evidence/review | Low recall; representative street collision and normal/near-miss evaluation; useful replacement/fine-tuning |
| Fight candidates | Independent ONNX scene-level branch; teammate person-level branch optional | Current street fight is missed; neither branch proves road-rage motive |
| Human falls | Pose transition rule and optional teammate model | Many misses; short clips cannot fill 30-pose windows; road-only validation needed |
| Wrong-way | Continuous track movement against configured lane direction; one OTA category-22 example confirmed | Per-camera lane/direction setup; turns/reversals/identity errors; current combined replay not verified |
| Stationary/stalled vehicle | Ten-second tracked-position timer in a moving lane | Queue/parking negatives, a reliable stopped-vehicle positive, identity continuity; cannot infer mechanical breakdown |
| Crowd danger | Tracked count, motion disagreement, count-growth index and graph | Current rule misses escapes/has normal false warnings; no calibrated crush/stampede risk probability |
| Restricted zone | Explicit area/classes and sustained footpoint rule | User/scene must establish genuine restriction. Ordinary street walking is not automatically intrusion |
| Mugging | Manual suspected-mugging review/response label | **No dedicated automatic mugging classifier**; violent interaction is not proof of robbery |
| Browser alarm | Enable/Test/Silence/Mute; continuous latch on confirmed packets; saved actual-code checks include mocked audio and earlier browser latch checks | Real audible speaker observations and new integrated road replay must be checked; do not confuse test tone with detection |
| Evidence/review | Numeric boxes/skeletons on blank background, GIF, SHA-256, SQLite, acknowledgement persistence | Source/evidence separation must remain; hashes establish bytes, not factual incident correctness |
| Police/ambulance | Local response routing/request simulation with configured camera location | No real external dispatch/call/SMS; credentials/owned destination and explicit authorization required for an external test |
| Blockchain | Solidity contract on local Hardhat, current-chain verification, duplicate suppression and reset/session handling | Local volatile test chain only; no durable decentralized deployment |
| Evaluation/provenance | Frozen manifests, unknown-label masks, grouped sources, metrics, integrity guards and comparison panels | Many sources already consumed for development; obtain new locked independent tests |
| Road MP4 library | 8 pairs/16 decodable H.264 MP4s; old library UI verified before newest changes | Restricted-entry candidate includes courtyard; crowd is proxy; newest run-all interface not verified |
| Unified road-video run/graph | New `RoadVideoCheck`/`RoadVideoWorker` and UI files saved | **First priority: execute tests, resolve stale expectations/errors, replay all 16 with honest coverage** |

### New unified replay implementation: do not mistake code for validation

`RoadVideoWorker` subclasses the actual accident/fight replay worker. It adds
`SceneRules`, `TrafficRules`, a scene recorder, object/pose coverage and explicit
verdicts. `road_profile()` imports previously reviewed traffic geometry by source
path; otherwise lane direction/restriction remain unknown. The NJIT source has a
new AI-proposed road region, not a verified stationary-detector result.

`VideoZoneWorker` gained `configure_window()` and `source_timestamp()` hooks.
The OTA viewing MP4 is re-encoded at 30 FPS; the new profile interpolates original
capture timestamps using its source sidecar. That implementation must be checked
against the old original-clock trace before claiming identical motion decisions.

`dashboard/road_video_panel.py` now offers Start/Stop, enables sound through the
existing alarm component, places detected frames beside a model-score line graph,
and separately charts crowd/vehicle indices. Before Start it shows **threshold
lines only**, not fabricated zero-risk measurements. It hides previous scores
when a different source hash is selected and shows per-check coverage. Scene
configuration and the optional slower teammate branch are exposed.

The main guided-check controller still uses session key `anomaly_video_check`,
which may now hold a `RoadVideoCheck` subclass. The older actual-anomaly tab is
kept; overlapping rendering is guarded to avoid duplicate widget keys. These
compatibility paths, alarm persistence, tab switching, stopped runs and model reuse
are **untested after this edit**.

`REPLAY_API_VERSION` is now **5** in `edge/video_zone_check.py`; `dashboard/app.py`
expects 5 and reloads the explicit dependency chain once when an old process is
detected. Keep version/chain changes synchronized for future dependency edits.
Do not reload core model/alarm modules on every normal rerun. The user's already
running server may still need Refresh or a recognized restart to load this stage.

## 3. Models, architecture, preprocessing and exact checkpoint state

All model paths below are relative to the exact root in section 1. No trained
weights were modified during this handoff. Hashes in section 4 were recalculated.

### A. Active accident detector

- `artifacts/models/accident.pt`, 22,508,024 bytes; upstream
  `Udith-creates/Intellignet-Traffic-Incident-Detection`, commit
  `aa767361a97ad29ee15457e4689588ae57699978`.
- Verified architecture metadata: **YOLOv8s detection model**, one class
  `{0: 'Accident'}`. Stored training arguments say `yolov8s.yaml`, `epochs=25`,
  `imgsz=640`, `pretrained=False`. These are requested upstream arguments, **not
  a verified completed 25-epoch training log**.
- Exported checkpoint top-level `epoch=-1`, `optimizer=None`, `updates=None`:
  stripped inference export. Actual last completed upstream epoch is unknown.
- Live `.predict` receives OpenCV frames; Ultralytics handles its input transform.
  Extraction confidence floor .10; candidate regions retained at .60; no saving,
  source-frame export, preview window or crop output in the model call.
- Accident alert: score **>= .60 in two consecutive samples**; gaps > .7s reset
  continuity. Max box score is an uncalibrated score, not crash probability.
- Imported pretrained; **no local accident training completed** on WTS or the
  road-fight draft. Increasing size to 1280 did not fix the consumed misses.

### B. Active independent fight branch

- `artifacts/models/fight/violence_yolo.onnx` (38,018,598 bytes),
  `temporal_classifier.onnx` (39,840 bytes), plus
  `temporal_classifier.onnx.data` (required external weights; keep all three).
- Upstream pinned source: `NgMQuang/Lightweight-YOLO-based-real-time-violence-detection-on-CPU`,
  commit `430228c3507d3d5f3c63bfeaa3e10861e9663f37`; release-asset provenance in
  `docs/fight-weight-provenance.json`.
- Verified adapter contract: YOLO-family exported detector/features followed by
  temporal classification of **eight sampled feature vectors**. Do not call the
  shipped temporal head LSTM/ConvLSTM without inspecting its actual graph; its
  complete internal topology was not established in this handoff.
- Input `[batch,3,320,256]`: actual code path uses **BGR**, upstream letterboxing,
  CHW float32 /255. Training color convention is not independently verified.
- Classifier output must be two finite logits; stable softmax index **1** is
  the fight score. CPUExecutionProvider; live branch uses two intra-op threads.
- Live/replay target roughly 3.2 samples/sec; eight real features required, no
  repeating frames to fabricate a full window. Confirmation is **strict > .80**
  in two consecutive samples, with .7s maximum gap.
- No local training of these ONNX exports; upstream last epoch/optimizer unknown.
  ONNX files are inference assets, not optimizer-resumable training checkpoints.

### C. Active generic objects, pose and tracking

- `artifacts/models/road_objects_yolov8n.pt` (6,534,387 bytes), generic COCO
  YOLOv8n. Class IDs used: `0 person, 1 bicycle, 2 car, 3 motorcycle, 5 bus, 7 truck`.
  Imported inference export with epoch -1; original completed epoch unknown.
- Object extraction floor .10, max 100 detections. Each camera has independent
  class-separated ByteTrack state. Current defaults: high/new .25, low .10,
  buffer 6, match .80, score fusion true; reset on gaps > .7s. Track IDs are not
  proofs of identity and cannot guarantee correct association during overlap.
- `artifacts/models/road_pose_yolov8n.pt` (6,832,633 bytes), YOLOv8n-pose, COCO
  17 joints; imported from earlier hospital smoke-test assets. Epoch -1 export;
  no local pose-weight training. Lazy loaded when a fall branch needs pose.
- Scene boxes are normalized `[x1,y1,x2,y2]`; keypoints are `[x,y,confidence]`.
  Shoulder IDs 5/6, hip IDs 11/12; fall rule requires >=8 body joints at >=.3 and
  those four joints >=.3. Uses torso orientation, recent hip drop and two usable
  observations. Exact thresholds are in `shared/scene_rules.py`; no learned
  fall classifier was trained by that rule.

### D. Final teammate Intelligent-HADS checkpoint

**Owner report:** this is the final model associated with “80% accuracy.”
`storage/teammate_evaluation/model-status.json` records that confirmation.
Missing: original benchmark report, actual source split, completed epoch, training
seed/history and checkpoint-specific extraction cadence. Do not invent them.

Exact original TFjs directory:

```text
third_party/teammate-hads/public/models/cnn-lstm/
  model.json
  class_names.json
  group1-shard1of1.bin
```

Pinned source repository `https://github.com/Shreyas1105/Intelligent-HADS`,
commit `bde1efafd70576d862cc5a7f80b549d35ea6d72b`; private snapshot downloaded using
the user's authenticated access. Preserve attribution; do not upload it publicly.

- Class order exactly **`normal, fighting, fall`**.
- Inference adapter `edge/teammate_pose_model.py`: 30x17x3 input; per-frame
  Conv1d(3→32,k3,pad1), BatchNorm eps .001, Conv1d(32→64,k3,pad1), spatial mean;
  LSTM(64→64), LSTM(64→32), Dense(32→32,ReLU), Dense(32→3), softmax. This describes
  the verified inference topology; it does not reconstruct unspecified training
  dropout/optimizer history.
- Original TFjs graph/shards are converted to an equivalent PyTorch inference
  network without retraining. Keras/PyTorch LSTM gate and bias mappings are handled
  explicitly. Generated parity and six real-window comparisons exist; real-window
  maximum score difference was about 5.96e-8 on those cases.
- **MoveNet MultiPose**, not YOLO pose, supplies its training-coordinate convention:
  resize-with-pad 256x256 int32; up to six `[56]` pose rows. Poses matched to tracked
  people only when unambiguous, confidence/quality gates pass; 30 consecutive
  reliable poses retained per person, not mixed people or skipped-time padding.
- Normalize each frame's x/y about mean hips; divide by shoulder width, falling
  back to left shoulder-to-hip distance, minimum scale 1e-4. Preserve confidence.
- Fall/fighting must be the highest class, >=.80, with >=.10 margin over runner-up,
  in **two consecutive overlapping 30-pose windows**. Missing/gapped poses reset
  continuity. Current ~3.2 Hz live cadence is not confirmed as original training
  cadence; upstream extractor defaults every third source frame.
- CPU extractor assets: `artifacts/models/teammate_movenet/` (original TFjs),
  `artifacts/models/teammate_movenet_native/saved_model.pb`, `variables/*`,
  `source.json`, and OpenVINO `movenet.xml`, `movenet.bin`, `openvino-source.json`.
- `scripts/teammate_movenet_worker.py` uses project `.venv-hads`, CPU TensorFlow,
  or verified OpenVINO CPU conversion when present. Pixel payloads pass locally
  through bounded stdin/stdout, not cloud or source-frame evidence files.
- No local training/replacement of the final teammate checkpoint. This branch
  does not classify vehicles, collisions, wrong-way, mugging or stampedes.

### E. UA-DETRAC local vehicle training: two real completed runs

| Trial | Exact run directory | Completed progress | Candidate actually evaluated |
|---|---|---|---|
| Small masked-image pilot | `artifacts/models/detrac-pilot/20261012T173117Z/` | `results.csv` has epochs 1–20; final epoch 20; ~51.48s CSV cumulative time | `weights/best.pt` |
| Expanded ignore-aware pilot | `artifacts/models/detrac-expanded/20261012T185159Z/` | CSV epochs 1–20; final epoch 20; ~294.33s CSV cumulative time, provenance total ~304.76s | **`weights/last.pt`**, deliberately fixed final epoch |

Both start from pinned generic YOLOv8n objects, train **one pooled class
`0: vehicle`**, and remain **offline**. They lose the generic person/motorcycle/etc.
class interface, so do not replace `road_objects_yolov8n.pt` with either.

Hyperparameters verified in `edge/train_detrac.py` and run `args.yaml`:
20 epochs, input 640, CUDA device 0, batch 8 (CPU fallback 2), workers 0, no image
cache, AdamW, lr0 .001, lrf .1, freeze first 10 layers, seed 154, deterministic,
AMP false, patience epochs+1, no plots. Expanded run uses `IgnoreRegionTrainer`,
no geometric augmentation/mosaic/mixup/cutmix/copy-paste/flips. `args.yaml` retains
HSV .015/.7/.4; provenance text says color disabled, so that prose conflicts with
the saved arguments. Verify actual augmentation transforms before describing
expanded training as color-augmentation-free. Both configs must be preserved.

Expanded ignore loss is tied to **Ultralytics 8.4.170** internals. Unlabelled-region
classification anchors are ignored, but positives/labelled target anchors retain
supervision. Its provenance records 2,200 loss batches and 8,461,820 ignored-anchor
visits. Ordinary internal mAP is not ignore-aware and is not final model selection.

**Exact-resume limitation:** safe inspection of the ZIP pickle opcodes confirms
top-level `epoch=-1`, `optimizer=None`, `updates=None` for all four exported local
`best.pt`/`last.pt` files. The completed epoch is verified from CSV/provenance, not
that stripped field. The selected small-pilot best epoch is not established here;
expanded uses final epoch 20. Do not claim optimizer-continuous resume at epoch 21.

### F. Offline DETR accident comparison

- `artifacts/models/comparison/detr/model.safetensors`, 166,496,880 bytes;
  accompanying `config.json`, `preprocessor_config.json`, `README.md`.
- Published DETR traffic-accident checkpoint, repository
  `hilmantm/detr-traffic-accident-detection`, revision
  `38c6660dd2563da5eaf8ba62481b78ebec2fd5d6`.
- RGB, shortest side 800 / longest 1333, ImageNet normalization. Published class
  IDs 0 and 1 both map to accident; ID 2 vehicle. Retain both accident IDs, no
  silent relabel. Two-sample .60 policy used for fixed-policy comparison.
- Isolated `artifacts/comparison_dependencies/` contains transformers 4.44.2;
  it is not installed in the main environment. Read `edge/compare_accident.py`
  and `edge/recheck_accident.py` for the pinned load path.
- Imported comparison model, **no local DETR training**, no live installation,
  no known upstream last completed epoch/optimizer state.

### G. Offline RGB ResNet18 + LSTM trainer and new street-fight trial

- Backbone `artifacts/models/training/resnet18-f37072fd.pth`, 46,830,571 bytes,
  official ImageNet pretrained; not already a street anomaly model.
- `edge/train_temporal.py`: frozen ResNet18 → 512 features per frame →
  LSTM(512→64) → Linear(64→number of selected binary heads). **Not ConvLSTM.**
  No verified ConvLSTM training/integration exists in this project.
- 16 distinct uniformly spaced frames per equal-duration labelled window;
  sequential decoding; full-frame RGB black-padded aspect fit 224x224 bilinear;
  float /255, ImageNet mean [.485,.456,.406] and std [.229,.224,.225]. CNN batches
  of four; numeric feature cache keys include source bytes/time span/backbone/
  preprocessing/frame count. Cache is private derived visual data, not anonymous
  skeleton evidence.
- Masked binary cross entropy with logits; `null` labels ignored. AdamW lr .001
  (other optimizer defaults as implemented, not separately frozen in run logs),
  batch 8, gradient norm clip 1.0, seed 154, default max 20 epochs, early stopping
  after five non-improving validation-loss epochs, candidate cutoff .50. Limit
  1,000 windows loaded into RAM. Test rows are excluded from optimizer and
  validation selection; trainer has **no separate held-out test execution**.
- `storage/training/setup_check.json` is a generated-input software check:
  artificial loss .698575→.334250 on GPU; explicitly no anomaly training and
  **no candidate checkpoint saved**. Unit-test temporary training also does not
  constitute a retained real-data anomaly checkpoint.
- **Current retained real-data temporal epoch/step: none.**
  `artifacts/models/training/runs/` does not exist at inspection. No current
  `candidate.pt`, optimizer state or resumable RGB-LSTM run was found.
- `data/training/road-fight-trial.json` is newly drafted, not trained. Its separate
  path matters: the existing wrapper defaults to the unrelated WTS manifest.

## 4. Model fingerprints and protected checkpoint inventory

Recomputed SHA-256 values during this handoff (read-only):

```text
artifacts/models/accident.pt
  2c75218e3acc597b93310a13af94b3472eb43e8bee852d81f3eefcbc9612f456
artifacts/models/road_objects_yolov8n.pt
  31e20dde3def09e2cf938c7be6fe23d9150bbbe503982af13345706515f2ef95
artifacts/models/road_pose_yolov8n.pt
  c6fa93dd1ee4a2c18c900a45c1d864a1c6f7aba75d84f91648a30b7fb641d212
artifacts/models/fight/violence_yolo.onnx
  46deb81202325dd2094fea7a0b3fdfc6e23eaa27d90ab347d837c8d162b5f096
artifacts/models/fight/temporal_classifier.onnx
  933c7163415cc8cf5fe763009f90b2e8aa1d42b010cec469918441f1e949143b
artifacts/models/fight/temporal_classifier.onnx.data
  ddbfe114e58b327ed6d0b2266e59696544feecd8bd6a30cf3ac69c6e5c809e52
artifacts/models/detrac-pilot/20261012T173117Z/weights/best.pt
  9dba8ff08149314c5c51d8c6378bc6930f11a093033089991d5ce89e73f3501e
artifacts/models/detrac-pilot/20261012T173117Z/weights/last.pt
  92458c96ef2c48ce1f38fe052f3a7fe62f47323de06e2f74a11786ffcce55d2f
artifacts/models/detrac-expanded/20261012T185159Z/weights/best.pt
  54210f19753390727441a61ccd9f1a5427dc2242066880b2a0d0c6a445f47f74
artifacts/models/detrac-expanded/20261012T185159Z/weights/last.pt
  d0fe3cea225e8cc0e485169aa21dbef473d9193ebea122ec0dd218e1e8f80c6b
```

Additional pinned values in code/provenance (not all recomputed this handoff):

```text
third_party/teammate-hads/public/models/cnn-lstm/model.json
  6bb22473cd317b363809a9778f166c15d64e77054d053c8f8b9ea3dbfaacb3ca
third_party/teammate-hads/public/models/cnn-lstm/class_names.json
  18a7de308e6bb254dfb7be978d51fecf0bb6a0ec1890e9230e31bf1b5a9c6c42
third_party/teammate-hads/public/models/cnn-lstm/group1-shard1of1.bin
  deaddfb24632ff4bd6cfdd7f3c33ff319756f2e79fdc2678874405dea69cac24
artifacts/models/training/resnet18-f37072fd.pth
  f37072fd47e89c5e827621c5baffa7500819f7896bbacec160b1a16c560e07ec
artifacts/models/comparison/detr/model.safetensors
  9925eccd073b8fb7663ea231cf2205fe96fb0138d1cb1d29417995725a0618f3
```

## 5. Datasets, labels, preprocessing and splits

### UA-DETRAC: actually downloaded, trained and measured

Source `bratjay/ua-detrac-orig` Kaggle mirror, pinned **version 2**. Detection and
tracking XML annotation benchmark, not incident-class ground truth. Original
60-training/40-test recording split. Mirror licence recorded Unknown; do not
assume the same rights for every public mirror/derived asset.

- Small manifest `data/detrac/manifest.json`: 160 frames, 80 train/80 validation,
  40 evenly spaced per source. Train MVI_20011, MVI_20012; val MVI_20032, MVI_20033.
- Expanded `data/detrac-expanded/manifest.json`: 1,280 frames, 80 per recording:
  880 train/400 val. All 16 sources are from the original official training split.
  Train: MVI_20011, MVI_20012, MVI_20034, MVI_20035, MVI_40131, MVI_40141,
  MVI_40152, MVI_40962, MVI_40963, MVI_63521, MVI_63544.
  Val: MVI_20032, MVI_20033, MVI_40201, MVI_40981, MVI_63525.
- XML carries pixel boxes, original track IDs, vehicle categories, occlusion,
  truncation, ignore regions. Convert car/bus/van/others into **single vehicle**;
  clip boxes, exclude truncation >.5. YOLO label files contain
  `class_id normalized_center_x normalized_center_y normalized_width normalized_height`.
- `data/detrac/yolo/data.yaml` and `data/detrac-expanded/yolo/data.yaml` are actual
  training configs. Corresponding train/val image lists and label hashes are
  checked against manifests. Small trial masks ignore regions in images;
  expanded preserves original images and handles classification ignore gradients.
- Held-out sample: `data/detrac-holdout/manifest.json`, frozen
  `data/detrac-holdout/protocol.json` if present (inspect before use), and
  `storage/detrac-holdout/report.json`. 627 unique prepared frames support
  **320 detection + 320 tracking observations**, with overlap between selections.
  Eight official test sources: MVI_39031/39051 sunny, MVI_39501/39511 cloudy,
  MVI_40742/40743 night, MVI_40863/40864 rainy. 32 official test recordings remain
  unscored in that saved protocol. The eight consumed sources are now development
  evidence for future choices, not repeatedly fresh independent tests.

### Existing general accident/fight evaluation

`data/evaluation/manifest.json`: **nine development videos; zero test videos**.
Five ACCIDENT gallery collisions positive for accident with unknown fight labels;
walking and two vehicle-traffic clips negative for accident and fight; one upstream
fight compilation positive fight with accident unknown. Some compilation scenes
are indoors; keep this legacy set separate from road-only demonstration claims.

Labels are JSON booleans or `null` (unknown), with original source groups, source
hashes, review basis and split. Whole-clip positive means candidate presence
somewhere, not all frames positive. Evaluation policy is in `shared/evaluation.py`.

`data/evaluation/traffic_rules_manifest.json`: 12 development clips, no reserved
test split. It includes the three normal controls, two earlier uncertain OTA
examples, the reviewed roundabout category-22 wrong-way event and six UMN normal/
escape excerpts. Config and reviewed labels are distinct fields. Never infer truth
from whether a rule fires. Source-clock sidecars are required for irregular OTA
captures; MP4 playback FPS alone is not the original capture time.

### Fall/crowd/tracking diagnostics already used

- URFD / University of Rzeszow research sequences:
  `data/evaluation/urfall/manifest.json`, `urfall-additional/manifest.json`,
  `urfall-floor-controls/manifest.json`. Lossless RGB sources, source timestamps,
  publisher labels and separate AI-assisted source review notes in `docs/*source-review.json`.
  These are **staged indoor diagnostic** falls/crouches/bed/floor activities, not
  the requested street deployment data. Both live cadence and faster offline
  every-third-frame variants were consumed for development.
- University of Minnesota lawn/hall/plaza normal/escape excerpts share one
  original compilation. Not six independent recordings and not street-only
  stampede truth. See `docs/crowd-validation.md`.
- OTA category 22 is wrong-direction roundabout travel. Earlier category-23
  wrong-side/wrong-direction conflation was corrected; its uncertain labels
  remain unknown. Stationary subject review does not establish a continuously
  stationary ten-second vehicle or mechanical breakdown.

### WTS: planned, **not trained**

Teammate's Kaggle link was `nhnnguynngc/ai-city-challenge-track2-p1`. Earlier
inventory found 810 videos (~41.8GB) without adequate annotations. Access request
and annotations remained unresolved. `data/training/manifest.json` contains eight
planned overhead inputs (4 train/4 val), all source hashes, window times and labels
still null at inspection. No selected WTS video was registered as downloaded.

`data/training/pilot-plan.json`, `docs/wts-dataset-review.md`,
`docs/training-pilot.md` describe intended preparation. WTS phase IDs/captions and
box annotations are not automatically accident/fight/fall labels. Different camera
views/trims from the same source scenario must stay grouped. Do not silently
download tens of GB or relabel “avoidance” as a crash.

### Road/street demonstration library: 16 MP4s, not a training/test benchmark

`data/road_demo/manifest.json`, `data/road_demo/clips/<category>/{incident,normal}.mp4`.
Outputs are H.264, audio removed, full scene preserved, width at most 960, 30FPS;
all decoded to EOF in earlier preparation. Total prepared MP4 size 17.27MiB.
Original source recordings retained under `data/road_demo/sources/` (~852MiB).
Source hashes, time windows, grouping, licence caveats and output hashes are in
the manifest/download receipts. The source recordings are local offline inputs,
not coordinate-only evidence.

| Category | Incident example / normal comparison | Limits |
|---|---|---|
| Accident | Existing T-bone ~6s / ordinary traffic 20s | Reused development example |
| Fight | Fighting027, source 60–100s / 10–35s | Night street; current detector miss |
| Fall | Zenodo RSU scenario 3 with_fall / no_fall, both source 24–55s | Staged actual road-crossing research; same scenario group |
| Wrong-way | Full prepared OTA category-22 viewing clip / traffic control | Original time sidecar needed for rule evaluation |
| Stopped vehicle | NJIT highway source 25–70s / 75–100s | Publisher-processed overlays; cause unknown, not clean model benchmark |
| Crowd risk | Fighting027 source 99–115s / 35–58s | Fleeing/commotion proxy, **not stampede/crush ground truth**, shares fight source |
| Restricted entry | Burglary039 source 150–205s / 0–20s | Roadside gate includes courtyard; provisional and not strictly street-only; permission unknown |
| Mugging | Robbery032 source 28–50s / 0–22s | Attempted roadside bag robbery; no automatic mugging detector |

UCF mirror pinned revision `8d783bb55269300114f9773a3c068b48a4940e4a`;
temporal descriptions from UCA (`Xuange923/Surveillance-Video-Understanding`).
Fall source `https://zenodo.org/records/18375218`, Ramon Sanchez-Iborra and
coauthors, *Dataset for multi-perspective traffic video analysis*, CC BY 4.0.
Only two ZIP members were range-downloaded/CRC-verified, not the full 10GB archive.
NJIT original source and stopped-vehicle list are in the receipts and
`docs/street-video-pairs.md`. Annotation/code licensing does not imply unrestricted
redistribution of surveillance footage. The rejected corridor source Burglary084
remains on disk but was excluded from this library.

### New road-only fight trial: sources downloaded, labels draft, no training

`data/training/videos/road_fight_trial/` contains ten originals and receipts,
about 303MiB by rounded per-source download logs, bounded under 500MiB. They were
downloaded from the pinned UCF mirror and selected using UCA timed descriptions.
Contact sheets: `work/road-source-probe/trial-<source>.jpg`.

Draft manifest `data/training/road-fight-trial.json`:

- 23 **six-second** windows, class `fight` only, labels true/false.
- Train: 13 windows (6 positive, 7 negative), six distinct source recordings:
  Fighting017, Fighting020, Fighting036, Normal_Videos572, 575, 580.
- Validation: 10 windows (4 positive, 6 negative), four distinct sources:
  Fighting039, Fighting048, Normal_Videos581, 582.
- Same-source normal and fight windows stay in the same split. All numbered
  source names end `_x264`. Exact start/end times and hashes are in the manifest.
- Fighting027 and Robbery032 reserved from this new trial's training. Fighting027
  has already been examined as a development miss, so **it is not a blind final
  test**, even though it is source-disjoint from this proposed trial.
- Two proposed windows per source were sampled visually alongside publisher
  descriptions. **Three additional negatives still have reviewer text “needs
  explicit frame review before training”:** Fighting017-prefight,
  Fighting039-prefight, Fighting048-prefight (each 0–6s). Do not run training
  until those are reviewed; four-frame sampling is not whole-window adjudication.
- `work/prepare_road_fight_trial.py` is a bounded download/proposal helper;
  `work/register_road_fight_trial.py` created the draft. Neither is a trained
  model, a complete data curation workflow or a production trainer.
- Structural readiness passed with manifest digest
  `cfa8758b0c4b35fea125f7d9e17e848f1dbb908727ee7a7a6add0ffab599d7eb`.
  That digest will intentionally change after completing/revising reviews.
- No test split, no trial checkpoint and no trial epoch exist yet. Twenty-three
  correlated windows are a smoke/pilot dataset, not “huge reliable training data.”

## 6. Environment, dependencies and resource constraints

Verified by `importlib.metadata` and interpreter output at handoff:

| Main interpreter package | Installed version |
|---|---|
| Python | 3.11.15, 64-bit Windows |
| torch | 2.13.0+cu132 |
| torchvision | 0.28.0+cu132 |
| ultralytics | **8.4.170** |
| onnxruntime | 1.30.0 |
| streamlit | **1.64.0** (recent dynamic tab/fragment APIs are used) |
| numpy | 2.4.6 |
| pandas | 3.0.6 |
| Pillow | 12.3.0 |
| opencv-python | 5.0.0.93 |
| requests | 2.34.2 |
| PyYAML | 6.0.3 |

Main interpreter does **not** have TensorFlow, OpenVINO, transformers, scipy,
supervision or web3 installed according to metadata inspection. That is not an
error by itself: the corresponding optional runtime/dependency directories are
separate, and Ethereum uses Node/ethers rather than Python web3.

Road-local `.venv-hads/Scripts/python.exe`: Python 3.11.15, TensorFlow 2.20.0,
Keras 3.15.1, OpenVINO 2026.4.1, numpy 2.4.6, Pillow 12.3.0. No opencv-python in
that environment. `scripts/setup_teammate_model.ps1` / `edge/setup_teammate_runtime.py`
describe reconstruction; do not casually rerun setup over working fingerprints.
MoveNet is intentionally CPU-only on native Windows (`CUDA_VISIBLE_DEVICES=-1`).

Hardware/read-only system observations:

- NVIDIA GeForce **RTX 5070 Laptop GPU**, **8,151MiB VRAM**, driver **596.08**.
  At inspection `nvidia-smi` reported 7,731MiB free; this is transient, not a budget
  guarantee. Prior saved real GPU checks/training establish CUDA use; no new GPU
  computation was run for this handoff. Main wheel CUDA suffix/runtime is 13.2.
- Windows platform API reports build 26200 (platform string labels it Windows-10);
  do not infer the marketing edition solely from that string.
- Node **24.14.1**, npm **11.11.0**.
- Disk C: approximately 470,131,212,288 bytes free at inspection; changes over time.
- Physical RAM could not be verified: `Get-CimInstance Win32_ComputerSystem`
  returned access unavailable. Do not invent system RAM size.
- `tools/video-runtime/imageio_ffmpeg/binaries/ffmpeg-win-x86_64-v7.1.exe`
  is the existing local FFmpeg used for MP4 preparation.
- Keep workers=0, small training batches and bounded feature caches. GPU inference
  is serialized across cameras; optional CPU pose extraction and multiple streams
  can bottleneck independently of the GPU.
- Default uv/Ultralytics/temp folders were not always writable inside Codex's
  restricted shell. Use project-local cache/temp/config paths. Python/pip may be
  uv-managed; use explicit interpreter, and `uv pip --python` if reinstalling.
- No verified root requirements/lockfile for the whole evolving road app was
  found. The versions above are an observed snapshot, not a newly generated lock.
  Preserve the current runtime; audit any proposed upgrade, especially Ultralytics
  custom loss, OpenCV APIs, Streamlit tabs/fragments and TFjs parity.

Local blockchain pins in `blockchain/package.json`/`package-lock.json`:
Hardhat 3.18.1, ethers 6.17.0, solc 0.8.37; Solidity compiler target Cancun.
Node dependencies are under `blockchain/node_modules`. No npm install was run here.

## 7. Evaluation results: what the actual numbers mean

### Accident and fight development reports

`storage/evaluation/latest.json`: accident evaluated on 8 of 9 known-labelled
development clips: **TP1 FP0 TN3 FN4**, precision 1.0, recall .20, F1 .3333,
accuracy .50. The original six-clip result was .3333 accuracy; that is older and
not the current eight-clip comparison. One true positive is not reliable precision.

Same report's fight score is **TP1 FP0 TN3 FN0**, accuracy 1.0 on just **one
positive compilation and three negative clips**. It is tiny consumed development
evidence with unknown upstream training overlap, **not 100% street-fight accuracy**.

`storage/evaluation/accident-recheck/20261014T171935607796Z/report.json`:
fresh paired 4,168 decoded frames / 557 observations per model. YOLO flags 1/5
positives and 0/3 normals; offline DETR flags 4/5 and 1/3 normals. Fixed-policy
DETR development accuracy .75, with a normal-traffic false warning at 10.560s
and rear-end miss. Do not promote the earlier six-clip .8333 DETR number over this.

Actual anomaly integration reports:

- `storage/integration/anomaly-video-check/20261015T080124385853Z/report.json`
  and `20261015T080130676517Z/report.json`: inspect source names when identifying
  which is which. Saved checks establish T-bone confirmation at 1.28s, one private
  candidate; walking normal no alert. These are workflow tests, not an accuracy set.
- `data/road_demo/fight_replay.json` plus
  `storage/integration/street-pair-check/20261015T174613081338Z/report.json`
  (street positive) and `20261015T174626033204Z/report.json` (normal):
  **positive peak .781341, zero candidates; normal peak .386228, zero candidates**.
  The street fight is an operational miss under the unchanged strict .80/two-sample
  policy. Absence of the siren does not make its label normal.
- No completed saved result for the new unified `road-video-check` path was found
  or produced during the handoff.

### Vehicle detection/tracking (not anomaly classification)

| Dataset/protocol | Baseline precision / recall / F1 | Offline vehicle candidate precision / recall / F1 |
|---|---|---|
| Small UA-DETRAC val, 80 frames | .6842 / .9688 / .8020 | .5496 / .9856 / .7057 |
| Expanded val, fixed comparison setting, 400 frames | .7600 / .9600 / .8484 | .9091 / .9337 / .9212 |
| Expanded val, confidence selected on training split | .9257 / .9091 / .9173 (conf .30) | .9564 / .8957 / .9251 (conf .50) |
| Eight-source official-test detection sample, 320 observations | .8955 / .7125 / .7936 | .7842 / .6235 / .6947 |

Sources: `storage/detrac/comparison.json`,
`storage/detrac-expanded/comparison.json`, `storage/detrac-holdout/report.json`.
Held-out occluded recall baseline .8045 vs candidate .6897; tracking F1 .7398 vs
.6683, adjacent matched ID changes 27 vs 67. **Keep generic live multiclass model.**
These are box matching/sample tracking measurements, not collision accuracy.

Internal final-epoch CSV metrics (not ignore-aware validation or held-out claims):
small precision .95951, recall .91155, mAP50 .98010, mAP50-95 .67032;
expanded precision .81122, recall .84222, mAP50 .88992, mAP50-95 .62721.
They differ from original-image external evaluation; do not mix the protocols.

`storage/tracker_overlap_check/20261013T085258121256Z/report.json`: experimental
association increased matched-observation recall .629→.682 but unmatched tracks
268→400 and some rainy/night regressions. Candidate remains offline.

### Traffic, crowd and human limitations

- `storage/traffic_evaluation/latest.json`: reviewed wrong-way category-22 positive
  plus two negatives all correct on this small consumed set (TP1/TN2). Actual
  target confirmation at 15.728 original-source seconds. No broad accuracy claim.
- Stationary: only two eligible negatives, zero scored genuine positives; no
  valid accuracy. Earlier OTA white-car target moved; improved association only
  reached ~7.614s continuous timer, below required 10s. Five earlier warnings
  belonged to other vehicles. See stationary audit/diagnostic docs.
- Crowd: three labelled staged escapes were operational misses; two normal false
  warnings. Some positives excluded from scalar accuracy for insufficient tracks
  must still remain explicit operational misses, not disappear from the report.
  Optical-flow alternative detects only one and remains offline.
- `storage/teammate_evaluation/latest.json`: one known fight positive missed;
  three controls lack usable 30-pose decision pairs. Fight peak ~.459 in only two
  scored person windows. Excluded controls are not counted as correct negatives.
- Faster offline cadence gives 249 fight-demo scored windows, peak ~.464 and still
  no .80 alert. Person-crop experiment produces 50 walking windows all favouring
  fighting below threshold; parity checks did not reveal a graph translation bug.
- Initial URFD: faster cadence forms 27 windows, misses both falls, falsely flags
  a crouch at 4.317s (~.844). Torso-scale offline rule detects reused positives at
  faster cadence; extra frozen examples catch one new fall at 1.501s/current rate
  and 1.301s/faster rate but miss another. Bed controls quiet; floor controls have
  insufficient/partial lying-pose coverage. Those changes are not installed live.
- No validated stampede/crush risk percentage, automatic mugging result,
  independent project-wide 80%/90% or representative road-fall accuracy exists.

## 8. Known bugs, environment errors and unverified code risks

1. **Current integration not tested:** see section 2. Existing
   `tests/test_street_video_library.py` still asserts the old “previews reference
   footage” message in a library info box. Current source replaced that message
   with run-all controls. That assertion is stale by static inspection and needs
   a meaningful revised coverage test. Do not delete all failing tests to go green.
2. **No source-control safety net verified:** make a private backup before changes.
   Important data/weights/`storage`/tools and downloaded MP4s are ignored by
   `.gitignore`; copying source alone will not reproduce this environment.
3. **Cached Streamlit imports:** `runpy` entry point can retain old dependency
   modules. API-version bootstrap exists (current 5); match its reload chain to
   edited panels/controllers. Earlier tests briefly hit old/new class identity
   mismatches when code was edited during a suite run; rerun a fixed tree.
4. **Widget mutation error, previously fixed:** setting tab session state after
   its widget was instantiated produced `StreamlitWidgetAlreadyInstantiatedError`.
   The library handoff now uses `_select_for_detection` as a button callback before
   tab creation. Preserve that pattern and test it with the new controller.
5. **Port 8501 occupied / wrong directory:** use launcher ownership checks or
   8502; do not run `./scripts/run_dashboard.ps1` from inside `blockchain`. Use
   `Set-Location -LiteralPath` with quotes, not a bare spaced Windows path.
6. **Ultralytics settings permission:** full tests without project config env
   previously failed creating `AppData/Roaming/Ultralytics`. Set `YOLO_CONFIG_DIR`
   before importing Ultralytics. It is a shell/config error, not evidence that
   detector training failed.
7. **Restricted execution/network:** an older sandbox blocked Streamlit's asyncio
   localhost socketpair and stalled UI tests; restored local socket access allowed
   the 242-test log. Diagnose permissions before changing app code for that error.
8. **Rule assumptions:** newly proposed road profiles assume fixed-camera clips;
   camera pan/zoom invalidates displacement/count assumptions. NJIT geometry is
   not measured validation. Check original-clock interpolation, sampling gaps and
   scene truth before claiming wrong-way/stopped successes.
9. **Incomplete semantics:** three pre-fight negatives in the draft trial are
   flagged for review, while structural validation reports ready. That check only
   enforces fields/balance/hash/group rules; it does not adjudicate video truth.
10. **Checkpoint/prose mismatch:** expanded provenance says color augmentation
    disabled but saved args retain HSV augmentation. Treat exact saved arguments
    and inspected transformation code as stronger than optimistic prose.
11. **Saved-report staleness:** panels fingerprint code/data/models/cache. New code
    can intentionally invalidate older displays. Keep historical reports; create
    new versioned runs rather than rewrite hashes to force a green panel.
12. **Pillow warning in older hospital script:** `Image.Image.getdata` deprecation
    warning was observed, not a failed pose smoke test. It is not verified as a
    current road-dashboard error.

No current dashboard traceback or successful new-road replay was established in
this handoff. Potential integration faults are unverified until actually tested.

## 9. Exact next steps: resume work/training without losing the existing system

### A. First repair/verify the pending run-all-video integration

1. Read the six changed files listed in section 2, the existing camera-start guard,
   and `tests/test_street_video_library.py` before editing. Preserve alarm key
   `anomaly_video_alarm`, isolated stores and camera/peer mutual exclusion.
2. Test fixture-driven graph/status, selected-source changes, unsupported mugging,
   unknown lane/restriction, missing-pose states, gaps, EOF/failure/stop, original
   OTA clock and alarm latching. Never use reference labels to create alerts.
3. Run a real offline replay of each selected source through `RoadVideoCheck`
   after software tests pass. Save reports under new versioned
   `storage/integration/road-video-check/` folders. Review misses/false alerts,
   not just whether execution completes. Do not automatically open the webcam.
4. Browser-check Start/Stop, line graph beside frames, coverage table, threshold
   warm-up blanks, alarm Enable/confirmation/Silence and tab switching. Ask the
   user to listen if physical audibility is needed; screenshots cannot prove sound.
5. For every result say **“no anomaly detected by enabled checks”**, or incomplete/
   unavailable/unsupported where appropriate. Do not certify a video as safe
   simply because no alarm occurred.

### B. Start the new road-only fight pilot (NOT started yet)

**Future commands only; none executed for this handoff.**

First fully review the three 0–6s pre-fight windows and any other insufficiently
reviewed labels. Use original files, UCA descriptions and exact intervals, not
model scores. Record reviewer/method/basis honestly. Freeze a private snapshot of
the reviewed manifest. Add representative road negatives with crowds, arguing,
normal contact and camera motion; avoid teaching the model “people = fight.”
Retain all views/windows of each original recording in one split. Reserve new
unseen source groups for a final test; Fighting027 is consumed development.

After review, check this **explicit separate manifest**, not the default WTS one:

```powershell
& $roadPython -m edge.train_temporal --manifest 'data/training/road-fight-trial.json' --check
# Only after review and readiness pass, and with training authorized:
& $roadPython -m edge.train_temporal --manifest 'data/training/road-fight-trial.json' --epochs 20 --frames 16 --seed 154
```

Outputs will be **new** UTC-versioned directories under
`artifacts/models/training/runs/<timestamp>/`: `candidate.pt`,
`manifest.snapshot.json`, `report.json`; numeric feature caches under
`storage/training/features/`. Checkpoint saves state_dict, classes, frame count,
preprocessing, backbone/manifest hashes, seed, selected epoch and candidate .5
cutoff, **not optimizer state**. Trainer has no `--resume` option; this command
starts a new run, not a continuation of either the ONNX fight model or teammate
checkpoint. Do not claim their learned training was merged into the new head.

Validation loss selects a checkpoint. Validation accuracy is not held-out test
accuracy. Write a separate frozen source-group evaluation before adopting the
candidate. Its six-second/16-frame cadence also needs a matching inference adapter
before use in the ~3.2Hz real-time path. A trained file alone does not enable it.

### C. Additional vehicle fine-tuning

Existing wrappers can prepare/check/evaluate/retrain a new run:

```powershell
# Cached baseline comparison; writes its default report, so preserve it first.
.\scripts\run_detrac_pilot.ps1 -Expanded -SkipDownload
# NEW trial from the pinned generic base, not exact resume:
.\scripts\run_detrac_pilot.ps1 -Expanded -SkipDownload -Train -Epochs 20
```

These commands can overwrite default `storage/detrac-expanded/{baseline,candidate,comparison}.json`;
archive them first or use explicit versioned report paths in the underlying
evaluator. Training folders themselves are versioned. The wrapper does not
fine-tune from the last candidate; `edge/train_detrac.py` hardcodes the pinned
generic `MODEL` and has no `--resume` or alternate initial-weight CLI.

To add sequences, create a **new manifest/data root and protocol**, keep all old
files frozen, and adapt the preparation/training entry point explicitly. Preserve
ignore-region supervision and pinned loss API. For continuation from local
candidate weights, load a copy as **initial weights in a new run**, retain custom
`IgnoreRegionTrainer`, validated geometry, one-class mapping and full provenance.
Do not suggest `resume=True` on the stripped checkpoints; exact optimizer resume
requires an unstripped training checkpoint that is not currently available.

Before any adoption, measure person-class loss, night/rain/occlusion behavior,
tracking association, false road warnings and the existing camera regression.
The vehicle-only trial cannot improve accident/fall/fight classification by itself.

### D. WTS / teammate / other anomaly data

- WTS: obtain both authorised videos and useful annotations. The documented
  registration command is `run_training_pilot.ps1 -VideosRoot 'D:\WTS'`, then fill
  reviewed hashes/windows/labels in its own manifest and run `--check`. That path
  is an example destination, not a claim data exists there. Do not replace the
  existing WTS draft with the fight trial.
- Teammate: request original `test_evaluation.json`, `split.json`, source IDs,
  true extraction cadence and history. Shipped TFjs inference weights do not give
  an exact optimizer resume; establish the original training graph and coordinate/
  class semantics first. Never silently substitute YOLO poses for MoveNet inputs.
- Road falls need more distinct scenarios/subjects and real negatives, separate
  from the matched staged scenario-3 demo. Crowd needs defensible event/risk labels
  and independent normal crowds. Mugging needs its own defined labels/evidence and
  validation; a fight score is not a mugging head.
- Recent online research (availability must be rechecked before downloading):
  UCA offers timed descriptions for filtering street-only UCF sources;
  `https://github.com/Xuange923/Surveillance-Video-Understanding`.
  DoTA authors `https://github.com/MoonBlvd/Detection-of-Traffic-Anomaly` provide
  road anomaly clips/annotations, but mostly dashcam and ~55GB full data; moving
  viewpoints do not fit the current fixed-camera trajectory rules.
  NTU CCTV-Fights `https://rose1.ntu.edu.sg/dataset/cctvFights/` requires request/
  approval and use terms; it is not unrestricted immediate street-only data.
  No DoTA or NTU dataset was downloaded in the latest work. Review bounded plans,
  access/licensing and scene labels before downloading; do not bypass approvals.

## 10. Protected files, verification and acceptance criteria

### Preserve before modifying anything

- All original model files and hashes in section 4; final teammate checkpoint,
  MoveNet originals/native conversion receipts, DETR and original ResNet backbone.
- Both UA-DETRAC run directories in full: `weights`, `args.yaml`, `results.csv`,
  `provenance.json`; all old training/evaluation manifests and protocols.
- `storage/incidents.sqlite3` plus any associated SQLite WAL/SHM files while live,
  `storage/incidents.json`, `storage/evidence/`, acknowledgements/simulated requests,
  local camera configuration and `storage/ledger/`. Make a consistent backup with
  the app stopped or SQLite's backup API rather than an inconsistent live file copy.
- Existing `storage/evaluation/`, `storage/teammate_evaluation/`, traffic/detrac/
  integration reports, numeric caches and frozen plans. Never edit saved metrics,
  labels or hashes merely to make a result appear current.
- `data/evaluation/manifest.json` and `traffic_rules_manifest.json`, review/source
  provenance, original timestamp sidecars, lossless URFD data and original MP4s.
- `data/road_demo/manifest.json`, its receipts/source recordings and shared-source
  relationships; new trial original bytes/receipts and draft review flags.
- `third_party/source-manifest.json`, private teammate source/attribution and the
  earlier hospital project. User scope is road monitoring, not deleting history.
- Working environments, project FFmpeg, vendored comparison dependencies and
  blockchain lockfile. A Claude subscription/runtime does not make these files or
  the existing GPU environment automatically available on another machine.

Do not change alert thresholds just to make selected demonstrations sound an
alarm. Do not merge unrelated checkpoints by copying/averaging files. Do not turn
off integrity guards or count unknown/insufficient predictions as correct negatives.

### Suggested verification commands for the next coding session

Use section 1's root/interpreter/config/temp setup first. These are **instructions
for a later verification session**, not runs performed during this handoff.

```powershell
# Read-only file-availability preflight; does not load a camera/model:
.\scripts\run_demo_readiness.ps1

# Focused replay/library tests (after reviewing/updating stale UI expectations):
& $roadPython -m unittest discover -s tests -p 'test_street_video_library.py' -v
& $roadPython -m unittest discover -s tests -p 'test_anomaly_video_check.py' -v
& $roadPython -m unittest discover -s tests -p 'test_video_zone_check.py' -v

# Full regression WHEN synthetic training fixtures are allowed:
& $roadPython -m unittest discover -s tests -v
```

**Important:** the full suite includes `tests/test_temporal_training.py`, which
runs short generated-video/artificial optimizer-training fixtures in temporary
folders. It does not train a retained real anomaly model, but under a literal
“do not start any training” instruction, **do not run that full suite**. It was not
run for this handoff. The saved 242-test result remains historical.

Additional isolated checks, after reviewing their side effects and preserving
default output reports:

```powershell
.\scripts\run_fight_demo.ps1
.\scripts\run_accident_demo.ps1
.\scripts\run_live_pipeline_check.ps1
.\scripts\run_detrac_holdout.ps1 -SkipDownload
```

The last command reuses/overwrites the existing holdout output and consumes an
already evaluated set; prefer a new versioned output/protocol for new decisions.
Smoke checks run inference, not accuracy training. Avoid unnecessary repeated runs.

For local ledger demonstration, use two root-folder terminals:

```powershell
# Terminal 1: leave running; test accounts only, in-memory state resets on restart.
.\scripts\run_blockchain_node.ps1
# Terminal 2:
.\scripts\run_blockchain_demo.ps1
```

The demo writes to the **local test chain** and isolated test database, not external
emergency services. `blockchain` npm tests start isolated local nodes; historical
six Ethereum tests passed, not rerun here. Do not expose local test private keys
or bind the RPC publicly. Saved receipts alone do not prove current-chain matches.

### Acceptance checks before calling the current changes finished

1. Current software tests pass on a fixed source tree, with a new dated log and
   no silent removal of stale/missing-coverage checks.
2. Each MP4 can run actual enabled models/rules; decoded EOF, real timestamps,
   per-check unavailable/unsupported states and selected-source hashes are saved.
3. A genuine detector/rule confirmation drives the real alarm component and
   verified blank-canvas evidence. Video/reference labels cannot drive alerts.
   Confirm latching until Silence/Mute; separately record actual human sound checks.
4. Both positive and normal road sources are assessed. Misses/false alerts remain
   visible; no safe/normal certification for unassessed mugging/restriction/geometry.
5. New trained candidates remain separate until frozen source-group evaluation
   beats an appropriate baseline without regressing other required capabilities.
6. Multi-camera camera-start guards, peer replay exclusion, persistence and no
   external dispatch remain intact. Real multi-camera performance is measured
   before advertised as demonstrated.
7. Update the canonical status and final report/presentation with scoped actual
   numbers, not owner confidence or the count of passing software tests.

### Key reading order for Claude Code

1. This file, especially the interruption boundary and untrained draft.
2. `edge/road_video_check.py`, `dashboard/road_video_panel.py`,
   `dashboard/street_video_panel.py`, `dashboard/anomaly_video_panel.py`,
   `edge/video_zone_check.py`, `dashboard/app.py`.
3. `edge/live_monitor.py`, `shared/scene_rules.py`, `shared/traffic_rules.py`,
   `shared/alert_policy.py`, `shared/live_incidents.py`, `shared/scene_events.py`.
4. Actual model/data manifests and current reports, then the tests for those paths.
5. `docs/demo-runbook.md`, `docs/street-video-pairs.md`, `docs/training-pilot.md`,
   `docs/ua-detrac-expanded.md`, `docs/ua-detrac-holdout.md`,
   `docs/final-model-and-fight-branches.md`, `docs/accident-paired-recheck.md`.

Older README/status entries are dated history and can contain superseded defaults
(for example, T-bone default versus the newer street-fight selector) or earlier
test counts. The new unified pipeline is source-present but not yet validated.
Prefer concrete code/manifests/log dates plus this handoff's explicit evidence
level over any optimistic historical summary.

---

## 11. Session log — Claude, 18 October 2026 (no code changed)

Shared-folder rule from the user: **all work by Claude or Codex goes in this
folder, and each agent appends a dated note here before stopping.** The user
switches between agents depending on usage limits. **No coding until the user
confirms datasets.**

### Read-only inspection findings (new since section 8)

- `dashboard/road_video_panel.py` → `road_results()`: when a run has started
  but no sample exists yet (or it is stopped before the first sample),
  `pd.DataFrame(rows)[['video_seconds','stalled','wrong_way','crowd']]` raises
  `KeyError` (reproduced with pandas on an empty list). Needs a `rows` guard.
- `tests/test_street_video_library.py` still asserts "previews reference
  footage" (stale). No `tests/test_road_video_check.py` exists.
- OTA wrong-way clock mapping checked statically: viewing clip 564 frames @30fps,
  original 188 frames @10fps, sidecar 188 timestamps (21.637s span). Index/3 maps
  correctly and the sampled frames match the old 10fps trace. Runtime equality
  with the 15.728s confirmation is **still unverified**.
- `road_profile()` runs on every Streamlit rerun (hashes + opens video) and has
  no error handling. Accident/fight clips show two start paths (new Start and the
  old "Use this video…" button).
- Still nothing in `storage/integration/road-video-check/`. Fight trial still has
  3 "needs explicit frame review" windows.

### Crowd / possible-stampede detection — added to the unfinished list

Status: **not done.** The experimental crowd index (count, growth, motion
disagreement, 0–100) exists and is graphed. It missed all 3 staged UMN escapes
and gave 2 false warnings on normal clips; optical-flow variant caught 1/3 (kept
offline). The street "crowd risk" demo is a fleeing proxy from Fighting027, not
stampede truth. No calibrated risk probability.
Needed: labelled real crowd-surge/crush footage (no credible public set found
yet), extra normal crowds for false alarms (ShanghaiTech Campus, UCSD Ped),
re-tuning without fitting to the 3 UMN clips. Present as an "experimental
crowd-anomaly index", not stampede detection, until validated.

### Dataset candidates (user is confirming; nothing downloaded)

| Anomaly | Candidates | Notes |
|---|---|---|
| Fight | UCF-Crime Fighting/Assault + UCA (existing workflow), Surveillance Camera Fight Dataset (~300 clips, open), RWF-2000 (official source, filter to street), NTU CCTV-Fights (request) | Add hard negatives (crowds, arguing, contact) |
| Accident | TAD (github.com/yajunbaby/TAD-benchmark), CADP, TAR 2026 (HF `nvidia/PhysicalAI-Traffic-Anomaly-Reasoning`, CC-BY-4.0) | TAR reuses UCF/Accident-Bench: group by original source to avoid leakage; labels are text, not frames |
| Road falls | More scenarios from Zenodo 18375218 | Only reliable road-fall source found |
| Stopped vehicle | More OTA stationary events, TAR text search ("stalled/stopped"), NJIT demos | **AI City 2019–21 Track 4: user requested access >1 week ago, no reply — do not plan around it** |
| Wrong-way | More OTA category-22 events | Rule; needs eval clips, not training |
| Crowd | ShanghaiTech Campus, UCSD Ped (normals only) | No stampede ground truth |
| Mugging / restricted zone | UCF Robbery (too few) / none needed | Keep manual review / geometry rule |

### User goal: 90% accuracy

The user needs 90%. Honest position to keep across agents: a single project-wide
90% cannot be claimed. Achievable path: pick specific anomalies (fight and
accident are the realistic candidates), define the metric (e.g. clip-level
accuracy or F1) on a **frozen, source-grouped held-out road test set** that was
never used for training/tuning, then train/compare against it. Report each
anomaly separately with its test-set size. Do not lower thresholds or reuse
consumed development clips to reach 90%.

### Next agent: start here

1. Wait for user's dataset confirmation. 2. Back up source + `storage/incidents.sqlite3`.
3. Fix empty-rows crash, update stale test, add `test_road_video_check.py`.
4. Replay all 16 clips → versioned reports. 5. Then dataset download + fight/accident trials.

### Codex cross-agent clarification — 18 October 2026 (read-only audit; documentation only)

Gowri requested answers to Claude's eight clarification questions. No source code,
training, inference, tests, dashboard execution or downloads were performed in
this clarification. Only this dated note was appended. No other unlogged Codex
implementation changes have occurred since the 16 October handoff.

1. **Upstream training contamination:** the pinned
   `third_party/fight-detection/README.md` explicitly says the models were trained
   on a custom RWF2000-derived dataset; Hockey Fight, Movie Fight and RLVS are
   described as testing without training on them. This is the publisher's claim,
   not an independently recovered training inventory for the v2 weights. Exact
   source IDs/splits and whether any reported evaluation influenced model selection
   are unknown. Treat RWF2000 as potentially training-exposed for these ONNX assets;
   do not advertise its reused scores as independent. The Udith README only calls
   accident training data a "Custom accident dataset". CADP/TAD/ACCIDENT overlap
   is unknown. The emergency-vehicle Roboflow YAML is not accident-model lineage.
   Shreyas's README explicitly claims RLVS + SCFD + an unnamed public fall dataset.
   His actual source IDs and checkpoint-specific splits remain unknown. Neither
   `split.json` nor `test_evaluation.json` was found under the local teammate/data/
   storage trees. Script defaults (seed 42, source split .6/.2/.2) are not evidence
   that the shipped checkpoint actually used those exact files/settings.

2. **Exposure inventory is broader than sections 5/7:** these cover main dataset
   groups, not every downloaded/viewed asset. Explicitly include the Udith
   `rear_collision_10.mp4` (= local `data/source/accident_sample.mp4`), bundled
   `testing1.mp4`, `testing2.mp4`, and ambulance-drive-by WEBM (the last three are
   downloaded archive contents; viewing/testing history unknown); upstream fight
   `ViolenceDetector/demo.mp4` and bundled `assets/demo.gif` (GIF use unknown);
   Pexels walking, both Roboflow supervision vehicle clips, the same walking upload
   duplicate; earlier hospital `ultralytics.com/images/bus.jpg` pose smoke test;
   generated numeric/synthetic test media and the laptop webcam session. Also count
   rejected Burglary084 as viewed/downloaded rather than clean unseen footage.
   The 10 road-trial originals, 16 derived library clips, other main manifests,
   UMN compilation/excerpts, all 10 URFD sequences, OTA inputs and source stills,
   and UA-DETRAC sampled recordings are already covered in sections 5/7. UCA
   annotations for additional candidates were read without downloading their
   videos: the 30 candidate IDs in `work/selected-road-ucf.txt` document that
   metadata exposure. Derived crops/previews/contact sheets share their original
   source groups. No claim of a complete historical browser/download ledger is
   possible; unrecorded exposure is unknown.

3. **90% scope:** Gowri wanted improved accuracy, but supplied no verified college
   rubric, mandated metric, anomaly-specific requirement or required test set.
   These are unknown. Fight/accident-only evaluation is a proposed tractable scope,
   not a previously agreed limit on the requested broader features. Define the
   metric and denominators with Gowri; report per anomaly, imbalance baselines,
   recall/F1/false warnings and coverage rather than one inflated project number.

4. **Dataset proposal:** support frozen source-group splits before training, with
   separate validation and test roles, street-only review and hard negatives.
   RWF2000 cannot be a clean independent test for the current RWF-derived ONNX
   weights without an authoritative overlap audit. SCFD is also upstream-declared
   training for the teammate model. CADP/TAD accident overlap remains unknown.
   Group duplicate original events across datasets, not just filenames. Keep
   Fighting027, Robbery032, all 10 trial sources and previously consumed gallery/
   development sources out of a new final test. A 20% fraction alone does not
   ensure enough independent positive/negative events. No CADP, TAD, RWF2000,
   SCFD, TAR, NTU or DoTA footage was directly downloaded or requested by Codex.
   TAD/DoTA/TAR/NTU/RWF were researched as candidates; that is not acquisition or
   definitive rejection. Existing pretrained models may nevertheless incorporate
   those sources. Additional UCF footage and the 10-source trial were downloaded
   as documented; the trial has not trained.

5. **AI City request:** Codex's traceable earlier conversation concerns the WTS /
   AI City 2024 Track 2 access form and its Kaggle mirror, not a verified separate
   2019–21 anomaly-track request. Section 11's no-reply claim is Claude/user-reported;
   Codex did not inspect email, send an author message, or obtain another authorised
   2019–21 mirror. Exact later request/recipient/reply status is unknown. Dropping
   that dependency is reasonable; do not treat WTS as interchangeable traffic-
   anomaly ground truth.

6. **Pending negative review:** all three Fighting017/039/048-prefight records
   still say "needs explicit frame review before training". Codex has not reviewed
   them since the handoff; any unrecorded human/other-agent review is unknown.

7. **New road replay:** Codex has not run it, its dashboard or its tests after the
   handoff. `storage/integration/road-video-check/` is still absent. Last saved
   passing regression log remains 242 tests predating new road code. Claude's
   empty-rows KeyError is consistent with the current unguarded dataframe column
   selection; it was not previously observed by Codex and remains unfixed. It is
   not permission to fix it before Gowri confirms the implementation/data plan.

8. **Agreement:** future Codex project writes stay in this road-surveillance
   folder; append a dated section-11 note before stopping, and allow one agent to
   edit at a time. Existing external Python runtime and old hospital artifacts may
   be read for compatibility/history; do not modify them. No automatic cross-chat
   synchronization or file locking is assumed. Wait for Gowri's confirmation
   before coding/downloading/training; documentation clarification is the only
   write in this session.

### 18 October 2026 — Codex: authorised dataset acquisition and live download handoff

Gowri explicitly chose Codex to execute `DATASET_PLAN.md` downloads. This is a
new acquisition stage, superseding the earlier "no downloads in this session"
statement above for this dated stage only. Existing app source, model weights,
thresholds, manifests, predictions and databases were not changed. No training,
fine-tuning, model inference, dashboard/camera runs or regression tests performed.
No packages installed/upgraded; the existing shared Python runtime was reused.

**Read `DATASET_DOWNLOAD_STATUS.md` for the live status**, not a claim that all
payloads are finished. All new payloads are under `data/external/<dataset>/raw/`.
`work/dataset_acquisition_20261018/batch-status.json` records the runner heartbeat,
per-job state and PID; logs and resumable acquisition helpers are alongside it.
The active Codex-hosted runner is executing `run_batch.py` (Codex exec session
93835). It runs at most three dataset helpers concurrently, retries an incomplete
helper once, and stops each attempt after six hours. It updates the status report
every 20 seconds. Keep the laptop awake and Codex running. No author form was
submitted and no background training or emergency alerts will occur.

Verified now:
- SCFD: all 300 MP4s (150 fight / 150 non-fight) plus README, LICENSE and videos.txt
  are complete: 303 files, 91,552,970 bytes. Git blob checksums and a separate local
  SHA-256 recheck passed. Receipts: `data/external/scfd/receipt.json` and per-file
  `.download.json`. Mixed scenes, road filtering still pending. Train/val only.
- UCF-Crime: 85 new originals selected by UCA road/street/sidewalk/roadside captions
  and duration <=650s, 1,702,180,344 bytes planned from pinned
  upstream file metadata. Categories: 19 Fighting/Assault, 24
  RoadAccidents, 24 Normal, 6 Robbery, 6 Burglary, 6 Stealing. The known 14 consumed
  UCF sources were excluded. **Eleven complete videos** passed upstream pinned
  HF LFS SHA-256/size verification at this checkpoint; more may finish later.
  Retrieval metadata is NOT visual scene confirmation, event review or labels
  for every frame. Selection manifest, exact source sizes/LFS hashes and UCA
  provenance are in `data/external/ucf_crime/`. All three publisher UCA JSONs match
  the previously cached annotation bytes at pinned UCA commit
  e478cb5b2277c6b7cf6a1dc4691021592003e216. Existing HF revision retained.
- CADP: complete `annotations_CADP.json` (568,340 bytes; SHA-256
  49a83c8c299e267626667638b83b9965efaa13ff728615e06f4205a886dabf4d) and the author
  release/terms text are saved with receipts in `data/external/cadp/`. Footage is
  NOT acquired: published frame archive ID returned404 and documented preview
  20.zip was not found in the inspected legacy Drive folders. Stage-1 dummy boxes
  must not be treated as object/crash ground truth. Research/noncommercial terms
  and citation obligations retained.

Still downloading/queued at this checkpoint:
- TAD author-linked ZIP, total 4,543,580,572 bytes; partial prefix and resumable
  ranges retained. Not usable as a complete archive until CRC verification passes.
  Exact member inventory and video count will be saved after completion. Publisher
  README counts conflict; do not claim a verified video count before inspection.
- OTA: two new events each from labels22/23/25 are planned (six total); original
  JPEG bytes/timestamps and full publisher object/time annotations will be saved.
  One event had completed during an initial transfer and is cached, but the full
  dataset receipt is not yet complete. Previously consumed development intervals
  plus a 60-second buffer are excluded. Stationarity does not prove breakdown;
  wrong-side label23 does not automatically mean reversed movement. Label scope
  and lane-direction review remain necessary. CC-BY-NC-SA-4.0.
- Road falls: four RSU MOVs from scenarios1/2 (fall/no-fall pairs), bounded ZIP-member
  extraction; entire 10GB ZIP is not downloaded. Scenario3 is excluded. Expected
  member sizes/CRCs are retained, and final members must pass CRC checks. CC BY4.0.
- UCSD: official 740,306,953-byte archive queued, publisher MD5
  5006421b89885f45a6f93b041145f2eb required. Walkway controls only, not stampede
  positives. Terms require inspection; no final split roles assigned here.

RWF-2000/NTU CCTV-Fights remain gated: Gowri must request author access in her own
name. ShanghaiTech Campus footage is deferred: author page/OneDrive link found,
availability and current terms not verified. AI City/TAR/WTS not acquired.
Underlying YouTube-video rights are not established by SCFD's repository MIT
licence; TAD standalone dataset licence remains unverified. Source terms and
provenance are retained; do not infer redistribution rights from public hosting.

**Coordination:** Claude can read completed data, receipts and the live report,
but must not edit the active acquisition helpers/status report/raw files or run
a second downloader while the current runner is active. `.part`/`.chunks` files
are incomplete and must never enter datasets. Check heartbeat freshness, logs and
process liveness if the report appears stale; a stale "running" flag alone does
not establish a live process. Individual helpers can resume after the runner has
stopped, using the existing interpreter documented in the live report. The runner
writes a final UCF LFS audit after all jobs stop; initial verified hashes are in
`work/dataset_acquisition_20261018/initial-integrity-check.json`.

No new source-group splits frozen. Cross-dataset original-event deduplication,
street/event review and training-overlap checks still precede final test freezing
and training. RWF/SCFD/RLVS remain training/validation only. Stampede and mugging
remain experimental; downloads do not establish 90% metrics or real positives.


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

### 19 October 2026, 15:20 IST — Claude: fight results verified, crash fix, road tests

Codex ran the handover (finalize → train → one frozen-test score) without the .bat; counts and
test hash match, test scored once. Run `video_runs/20261019T064927035614Z`, epoch 1 selected
on validation. Validation n=113: P .775 R .932 F1 .846. Frozen street test n=59 (23 fight / 36
no-fight, 14 recordings): TP21 FP6 TN30 FN2, P .778 R .913 F1 .840 at the unchanged 0.5
threshold. Precision is below the 80% floor; 6 FPs come from 2 recordings. Fixed the
road_video_panel empty-rows KeyError, updated the stale street-library assertion, added
tests/test_road_video_check.py; 247 tests pass (run with long-path TEMP). Backup in
backups/20261019-1505-claude/. Details in CLAUDE_WORKLOG.md.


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

### 19 October 2026, ~20:05 IST — Claude: TAD accident pipeline done (first candidate)

All 404 TAD videos visually reviewed (`work/tad_accident/review_verdicts.json`; 236 accident,
117 normal, 51 excluded; recording groups from footage/scene matching + aliases; 21 videos linked
to consumed/overlap-risky clips kept train-only). `finalize_tad.py` froze
`data/evaluation/road-accident-test.json` (sha256 73bdda2c…; 187 windows, 56 accident / 131 normal,
39 recording groups, fixed camera + clearly visible + no overlays only) BEFORE training. Run
`video_runs/20261019T162224260893Z` (epoch 1 by val loss): validation P .874 R .563 F1 .684;
frozen test scored once: TP44 FP21 TN110 FN12, P .677 R .786 F1 .727. Below the 80% floor.
Details and next levers in CLAUDE_WORKLOG.md.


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

### 19 October 2026, ~21:15 IST — Claude: 4 s accident context

Same reviewed windows, labels and frozen test; model input = 4 s causal context ending at each
labelled 2 s window (`work/tad_accident/make_context4.py`; test inputs derived one-to-one from the
frozen test and hash-linked). Run `video_runs/20261019T170505609852Z`, epoch 2 by val loss:
validation P .896 R .756 F1 .820; frozen test scored once: TP48 FP14 TN117 FN8, P .774 R .857
F1 .814 (2 s model: F1 .727). Precision still under the 80% floor.

### 19 October 2026, ~22:00 IST — Claude: 16-clip road replay

`scripts/run_road_replay.py` replayed all 16 street-library clips headlessly through the unchanged
road-video check (reports in `storage/integration/road-video-check/`, summary replay-20261019T171433Z).
0 of 8 incident clips confirmed in their category (accident 0.563, fight 0.781 just under thresholds;
stopped vehicle index 0; wrong-way not confirmed); the RSU fall pair both raise accident false alarms.
Wrong-way diagnosis: the original 10 fps OTA file confirms at 15.728 s through the same worker; the
30 fps re-encoded library copy does not (peak 42). Detection should run on the original source.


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

### 19 October 2026, ~23:05 IST — Claude: road check analyses original sources

The road-video check now runs detection on each library clip's verified original source over its
recorded interval (viewing copy still displayed; `detection_input` in every report; 3 new tests, 250
tests OK). Replay replay-20261019T172653Z: wrong-way incident confirms at 15.728 s and the accident
incident confirms at 1.28 s (both missed on the re-encoded copies); fight 0.793 and stopped vehicle
still missed; RSU fall pair still gives accident false alarms; other normals quiet.

### 19 October 2026, ~23:40 IST — Claude: fall-pair accident false alarms explained

accident.pt boxes groups of pedestrians on the crossing (0.68–0.77) with no vehicle present; it misses
the fallen person. A vehicle-overlap gate (accident box must overlap a car/bike/bus/truck from the app's
object model) removes both fall-pair alarms and keeps the library accident alarm. On 247 reviewed TAD
validation windows the deployed accident.pt detects 1 of 160 accidents (with or without the gate). No app
changes made; see `work/fall_false_alarm/` and CLAUDE_WORKLOG.md.

### 20 October 2026, ~00:40 IST — Claude: offline video accident option in the road check

`edge/video_accident.py` + road-check option `video_accident_enabled` (off by default; dashboard checkbox;
`run_road_replay.py --video-accident`): the 4 s R(2+1)D candidate scores beside accident.pt, hash-verified,
never routed to alarms. 5 new tests, 255 OK. Replay replay-20261019T182812Z: it flags the accident clip but
also 9 non-accident street clips (fight, fall, crowd, burglary, mugging, wrong-way pair). Wiring verified on
TAD validation (corr 0.977 with the eval path), so this is domain shift: no pedestrian-street negatives in
its training data. Next lever: add reviewed street/pedestrian negatives (e.g. UCF Normal + fight/crowd
no-accident windows already reviewed) to accident training; select on validation; score frozen test once.


<!-- codex-review-material-complete-20261020 -->
### 20 October 2026 (client date) — Codex: decode checks and48-frame review material complete

All originals preserved. No anomaly labels, project groups/splits, model training or scoring. Protected application/training/evaluation paths were not changed.

- Targeted full decode: 15/15 usable decoded sequences; 0 unusable. Nine container frame-count mismatches; native header-end seeking failed for all15. Use sequential frame PTS/count; decoder diagnostics retained. This proves review usability of returned content, not completeness of the original event/source tail.
- Accident sheets: 212 =197 prior candidates +15 decode-usable additions;48 timestamped frames each. Previous separate quality/overlap cautions remain; `new-accident-clean.txt` and prior screening decisions were NOT rewritten.
- Accepted extra2: 249 sheets;48 timestamped frames each; all2140 original timed UCA caption segments retained verbatim. No quarantined videos included. Captions are unverified publisher annotations, not assigned project labels.
- Background hints:229 videos;44 similarity pairs;10 multi-video hint components and181 singletons. These are unverified camera/background hints, NOT source-group or split assignments.

Outputs: work/tad_review/REVIEW_MATERIAL_SUMMARY.md; new-accident-decode-check.json; new_accident_timelines/index.json (+index.md/per-video.md); extra2_timelines/index.json (+index.md/per-video.md with all2140 timed UCA captions); new-accident-groups.json. Detailed verification: review-material-verification.json. Warning records:9 (repeated sample indices and/or unchanged publisher timing discrepancies; see JSON). Previous197-clean/32-withheld screening report/list unchanged. No protected files opened by these helpers. Sources stayed under data/external; outputs under work/tad_review and append-only documentation. No downloaded executable installed/run, no network acquisition. Keep-awake held during helpers then released. Machine-observed UTC artifact timestamps retained; human-facing completion date follows the supplied20 October client date.


### Section 11 append — 20 October 2026 — Codex data-only street pedestrian review and appendix complete

- Confirmed/refined new-accident camera hints:229 videos,1 higher-priority pair/component,43 weak leads retained,227 singletons. Updated old review summary/verification metadata to supersede initial44-pair broad pass. Hints only; no project groups assigned.
- Downloaded10 author-hosted raw MOT17/MOT20/TUD MP4s,208,748,470 bytes,three new collections under data/external/mot17_street_pedestrians, mot20_street_pedestrians and mot15_tud_pedestrians. CC BY-NC-SA3.0 terms and attribution retained; original-source conditions still apply. Per-source original/accepted/withheld receipts include SHA256.
- Cross-screened against1,367 reference video paths,all404 TAD originals,187 accident-test windows,59 fight-test windows,268 extra2,229 new-accident videos,consumed video sources and1,282 consumed DETRAC/OTA stills. Fresh source SHA checks and cached/recomputed aHash+pHash; thresholds a<=8,p<=12, low-texture omitted. No hit is not proof of independence. Both frozen manifest digests unchanged.
- Four similarity-withheld videos: MOT17-03/04 and MOT20-06/08 (matching pairs). Also withheld MOT17-09 for uncertain sheltered-arcade outdoor suitability. Originals preserved; withheld entries excluded from accepted index.
- Five accepted UNLABELLED review candidates: MOT17-08,MOT20-04,TUD-Campus,TUD-Stadtmitte,TUD-Crossing. Five1280-wide48-frame sheets,240timestamped tiles,index.json/index.md in work/tad_review/street_negatives_timelines/. RawSHA and sheetSHA/dimensions/sample counts verified. Sparse visual review does not certify incident absence. Lying-on-road negative remains unverified/missing. No labels/splits/model inference/training/scoring; no protected files edited. Keep-awake held during acquisition/screening/final verification and released afterward.
- DATA_APPENDIX.md written under work/tad_review: actual logged training roles versus downloads/plans, counts by units, provenance/licence unknowns and dedup limits; concurrent Claude street retraining recorded as started, not claimed completed. Evidence snapshot data-appendix-evidence.json. Reports street-negatives-dedup.json,street-negative-scene-review.json,street-negative-final-verification.json.

### 20 October 2026 — Claude: new footage labelled, retrain with street negatives, dashboard summary

Codex's new footage reviewed (30 accident + 123 street-normal videos kept, high confidence only; 3 dropped
for frozen-fight-test footage links). Accident (4 s) and fight (2 s) R(2+1)D retrained with street negatives,
chosen on validation; each frozen test scored once: accident P .654 R .946 F1 .774 (n=187, below floor);
fight P 1.000 R .870 F1 .930 (n=59, below 90% recall target). Dashboard: plain summary at the top (alerts
awaiting review, one status per detector, not-measured checks) with expanders for alert details, per-model
TP/FP/TN/FN, and limits. 258 tests OK. Details and next levers in CLAUDE_WORKLOG.md.

### 20 October 2026 — Claude: frozen street accident test

`data/evaluation/road-accident-street-test.json` (sha256 dcb8ba73…; 134 windows, 35 accident / 99 normal,
32 street recordings with no footage links to other data) frozen before training. Accident model retrained
without those recordings (run 20261020T094805233342Z, epoch 1 on val). Scored once: street P .667 R .400
F1 .500; traffic cameras P .735 R .893 F1 .806. Baseline TAD-only model on street: P .284 R .657 F1 .397.
Dashboard now shows each model's every frozen test; status follows the weaker one. 259 tests OK.

### 20 October 2026 (evening) — Claude: second-pass accident review, v3

69 excluded ACCIDENT-benchmark clips re-reviewed on zoom sheets built from publisher accident time/box
(work/new_footage/event_zoom_sheets.py); 50 confirmed crashes added to train/val only (add_second_pass.py →
data/training/tad-accident-street-v3.json). Run 20261020T143059165725Z (epoch 3 on val). Scored once each:
street test P .857 R .857 F1 .857 (n=134); traffic-camera test P .654 R .911 F1 .761 (n=187). Now the current
accident candidate (offline only). Traffic precision is the remaining gap. 259 tests OK.

<!-- Section 11 dated add-on -->


### 20 October2026 — Codex add-on A/B/C complete (data only)

Downloaded500 videos:143 remaining pinned UCF Robbery MP4s (2,868,006,998 bytes),zero remaining Abuse;357 SCVD v3 base converted Violence/Normal AVIs (270,034,958 bytes). SCVD publisher CC BY-NC-SA4.0 metadata retained; original rights conditions apply. UCF original/source usage terms remain; mirror is not independent footage licence. No RWF/SCFD/RLVS test use.

Dedup: 2114 reference videos,404 TAD originals,1282 consumed stills; includes old extra/extra2,new accidents,SCFD and four current frozen test/context manifests. SHA plus aHash<=8 AND pHash<=12;48..512 target frames with crop variants; any hit withheld, including weak/new-new backgrounds. No-hit is not proof of independence.

| Dataset | Downloaded | No-hit unlabelled review | Withheld |
|---|---:|---:|---:|
| ucf_crime_extra3 | 143 | 93 | 50 |
| scvd_public_v3 | 357 | 87 | 270 |

All500 sources have48 timestamped review tiles (24,000 total),1280px sheets;accepted-only index work/tad_review/extra3_timelines/index.json;withheld separate quarantined-index.json;all-index.json includes every source and cautions. 1083 UCA caption segments with original times/text verified verbatim. SHA256 of every original,sheet,background freshly rechecked. UCF143 pinned LFS SHA verified;SCVD357 selected ZIP CRC/size verified. Frozen manifests unchanged. Zero sheet errors.

No incident labels/splits/model training/scoring,source repairs or app changes; protected folders unchanged by Codex. Scene/camera suitability and event timing remain for Claude review; SCVD can include indoor scenes, Robbery does not mean fight. Originals remain under screening with explicit accepted/quarantined receipts, never automatically approved training data. Keep-awake held through helper completion/released afterward. Research/licence/skip table:work/tad_review/source_research/ADDON_FIGHT_SOURCES_20261020.md. Reports:extra3-dedup-report.json,extra3-summary.json,extra3-final-verification.json.

### 20 October 2026 (night) — Claude: validation-chosen threshold for the accident model

Threshold for v3 (run 20261020T143059165725Z) chosen on validation only (edge/val_threshold.py; grid 0.50–0.95,
max val F1) → 0.70. Each frozen test scored once at 0.70: street P .897 R .743 F1 .813; traffic P .731 R .875
F1 .797. Precision up, recall down; both still below the 80% floor. v3 @ 0.70 is the current offline accident
candidate. eval_video gained --threshold-file (checkpoint-matched, >= 0.5, no rescoring). 262 tests OK.

### 20 October 2026 (late) — Claude: extra3 fight review and retrain

180 accepted extra3 videos reviewed (two passes): 41 street-fight + 13 calm street 2 s windows kept (17 + 5 videos,
all street; UCF Robbery was nearly all indoor). Retrained fight (run 20261020T151516649338Z); epoch 4 and threshold
0.60 chosen on validation and logged before scoring. Frozen fight test scored once (3rd score of that test):
TP16 FP1 TN35 FN7, P .941 R .696 F1 .800. On a common validation set the previous fight model has lower val loss,
so it stays current (comparison run after the test score was seen — noted in the worklog). 262 tests OK.

<!-- Section11 dated wrap-up -->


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

### 21 October 2026 — Claude: final wrap-up

No test scored and no retraining. 262 tests OK; backup backups/20261021-claude-final/; dashboard restarted with
honest status lines (Accident ❌ F1 79.7% below floor; Fight ⚠️ F1 93.0%, recall 87% below target); results page
docs/roadwatch-results.html. Final handover with current candidates, test-reuse counts and next options is at the
end of CLAUDE_WORKLOG.md.

### 21 October 2026 — Codex weapon data-only add-on complete (section 11 dated note)

Research report: work/tad_review/source_research/WEAPON_SOURCES_20261021.md. Downloaded 5,149 Seville staged-CCTV JPG/XML pairs (5,134 no-hit review / 15 withheld), 141 synthetic Simuletic PNG/YOLO pairs (139 / 2), three SCVD short original AVI candidates (3 / 0), and one inert academic YOLO26n checkpoint. Dangerous Items 4,000 JPG/XML pairs downloaded/integrity verified but ALL WITHHELD: sample shows stock watermarks/product imagery, so underlying rights unresolved despite publisher CC BY metadata. Full structural audits: zero box-format issue records; semantic correctness unknown. Duplicate checks: 13,496 fresh-SHA references / 242,814 descriptors, no decode gaps, frozen manifests unchanged; 167 internal exact duplicate groups retained as hints, not independent recordings. Checkpoint SHA differs from 29 held weights; no checkpoint loaded. Receipts, original annotations and ZIP inventories retained. No project labels/splits/training/scoring; no Claude-owned files changed. Final own-helper process audit found none running; Claude dashboard left untouched.

### Section 11 — 22 October 2026: dashboard takeover complete
 backups/codex-dashboard-20261021T160918Z/ contains pre-edit dashboard/, shared/ and tests/, SHA manifests and the protected-file baseline. Presentation now has Live monitor / Alerts / Demo mode / Details; the front screen identifies live sources, pending alerts and offline-vs-live model status. Per-model P/R/F1, TP/FP/TN/FN, validation and test counts, test reuse (fight 3 / traffic accident 6 / street accident 4), known limits and experimental possible-weapon validation details remain on demand. Existing alert GIFs and matching retained score traces display without inferring unavailable history.

Demo mode reads the five verified DEMO_VIDEOS files and existing completed replay traces only. It does not invoke a detector or raise a new alarm. Expected accident alarm is ~1.3 s on the player; wrong-way ~13.5 s player time corresponds to original camera clock 15.73 s via the existing sidecar. Normal clips expect no alarm. Weapon example remains experimental/no alarm, with observed false-box notes. Its AVI has a separate hashed H.264 browser viewing copy in storage/dashboard_demo_previews/; originals are unchanged.

Retained Claude's final presentation refinements (live-source summary, capture-clock mapping, rule-index charts and eight new dashboard/demo regression tests). Browser checked Live monitor, Alerts (local evidence hash + actual saved trace), Demo mode (playback control + saved expected time/chart) and Details expanders. No cameras or model inference started during verification.

Full suite: 274 tests PASS; work/dashboard-takeover/full-suite-20261022-canonical-temp.log. Initial default-TEMP run had five pre-existing Windows short-name/long-name path alias failures (SHREEG~1 versus Shree Gowri) in temporary test fixtures; rerun used TEMP/TMP only for the child command, set to the canonical project-local work/dashboard-takeover/test-temp/. No source workaround or global environment change.

Protected fingerprint check: 220 files checked, zero changed/missing, including edge source, model weights, thresholds/reports, frozen manifests and demo media. No training, dataset relabelling, rescoring, model selection or threshold changes. Source change list and final verification are in work/dashboard-takeover/completion.json. Dashboard remains available on http://localhost:8501/.
