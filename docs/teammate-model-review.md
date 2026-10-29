# Teammate HADS model review — October 11, 2026

October 13 labelled-fall update: [four official research sequences](publisher-fall-evaluation.md) now supply two falls and two daily-activity controls. Their short duration leaves current-cadence scoring unavailable; faster offline sampling yields 27 scored windows, misses both falls and falsely warns on one crouch. Full lossless RGB decoding, source timestamps and research previews are verified. Faster cadence remains offline and the final weights are unchanged. All 188 Python tests and both-rate/four-preview/stale-manifest dashboard checks pass. These indoor development checks do not establish road/street accuracy or reproduce the original reported benchmark.

October 13 workflow update: [a fresh bounded saved-video check](fight-workflow-check.md) verifies one standalone fight candidate, private evidence/hash checks, persisted automated test review and the actual alarm code with mocked audio. The final teammate branch runs but forms no usable score window in that interval, so it does not veto the separate detector. All 184 Python tests and dashboard/alarm checks passed. No model weights were changed and no physical audio or independent accuracy result is claimed.

October 13 final-model confirmation: the owner confirms the downloaded checkpoint is final and is the one associated with the teammate-reported 80%. Existing model fingerprints are saved with that provenance; the weights remain unchanged. [The branch comparison](final-model-and-fight-branches.md) identifies the separate standalone detector as the reviewed positive compilation's alert source. [Real pose/crop checks](teammate-person-crops.md) improve scoring coverage and match the original graph on six real windows, but expose similar fighting scores on normal and confrontation inputs. This does not reproduce or disprove the teammate's benchmark percentage without its source report.

October 13 sampling update: [the offline comparison](teammate-cadence-comparison.md) increases usable fight-demo windows from two to 249 but still raises no 0.8-gated candidate (highest fighting score 0.464). Actual checkpoint cadence remains unconfirmed; copying upstream skipped-pose/highest-confidence-person preparation could mix times or identities. Per-person continuity and live cadence are preserved. All 171 tests and the comparison dashboard checks pass. No new weights are trained and no accuracy gain is claimed.

October 13 update: [the full four-video evaluation](teammate-video-evaluation.md) now measures this optional input path. Three negatives have no usable pose-window pair; the long fight demo has two scored windows with highest fighting scores around 0.459 but no alert at the unchanged 0.8 threshold. Fall references are unknown. All 167 tests pass. Earlier graph/smoke observations below are historical compatibility evidence, not verified 80% accuracy.

The private Intelligent-HADS repository was accessed after the user logged into GitHub and downloaded to `third_party/teammate-hads`. Snapshot commit: `bde1efafd70576d862cc5a7f80b549d35ea6d72b`. Archive provenance is in `third_party/source-manifest.json`. No upstream application, Supabase integration or AI-report service was started. This review does not modify the teammate's repository.

## What is included

- A React/TanStack application with browser TensorFlow.js, MoveNet MultiPose Lightning poses, COCO-SSD objects, human anomaly rules and Supabase persistence.
- Actual converted CNN–LSTM weights, not just training code: `public/models/cnn-lstm/model.json`, `group1-shard1of1.bin` and `class_names.json`.
- Three learned classes, in output order: **normal, fighting, fall**. There are no learned vehicle-accident, stalled-vehicle, wrong-way, mugging or stampede-probability classes.
- Input: one person's **30 × 17 × 3** pose sequence, using x/y/keypoint confidence. Hip-centered normalization uses shoulder width, falling back to torso length. Frame-level Conv1D layers (32 then 64 filters), joint pooling, two LSTMs (64 then 32 units), and a three-class softmax form the model. This is a pose CNN–LSTM, not a ConvLSTM over video images.
- Training scripts describe MoveNet pose extraction, 60/20/20 source-file splits, training, evaluation and export. Training data and saved split/test/training-history reports are not shipped.

## Verified locally

`node scripts/check_teammate_model.cjs` passed using the official TensorFlow.js 4.22.0 CPU bundle. All 18 weight tensors loaded through the layer-role ordering used by the upstream positional loader. Single- and two-person generated numeric batches returned finite three-class softmax outputs. The 213,004-byte weight shard has SHA-256 `deaddfb24632ff4bd6cfdd7f3c33ff319756f2e79fdc2678874405dea69cac24`.

Full report: `storage/integration/teammate_model_check.json`. This checks the model graph and weights, not MoveNet extraction, live camera operation, incident accuracy or calibration. The existing RoadWatch accident/fight models and thresholds are unchanged.

The standalone runtime is cached at `work/teammate-model-check/tfjs-4.22.0.cjs`, with npm SHA-512 archive verification and bundle provenance in `runtime-source.json`. An initial npm installation encountered Windows filesystem permissions; the compatibility check uses the verified standalone bundle and needs no upstream frontend dependencies.

## Python integration preparation

`edge/teammate_pose_model.py` loads the pinned TFjs float32 weights directly into an equivalent PyTorch inference graph. It verifies model/class/shard fingerprints, preserves class order, checks complete finite input windows and applies the checkpoint's hip/shoulder normalization. It does not deserialize a Python pickle.

Run `.\scripts\run_teammate_adapter_check.ps1` from the project terminal. It regenerates reference predictions using the original TFjs graph and compares the Python adapter on three generated numeric cases, on CPU and the laptop GPU. All six comparisons passed and the top class matched in each. Maximum absolute score differences were 5.96e-8 on CPU and 1.42e-5 on GPU. Explicit tolerances are 1e-6 CPU and 5e-5 GPU; default CUDA kernels can differ numerically. This establishes agreement on these fixtures, not all possible inputs or detection accuracy. Five focused tests passed for normalization, warmup/input rejection, confidence validation and changed-weight rejection.

Report: `storage/integration/teammate_adapter_check.json`. This adapter has since been connected to the optional live camera path, described below. The compatibility check still covers generated numbers only; it does not establish live-camera accuracy.

## Use it in the dashboard

The saved MoveNet model and isolated `.venv-hads` runtime are present locally. During this review we confirmed those paths exist, but did not run the setup or live-check scripts in this turn.

1. Run `.\scripts\run_dashboard.ps1` and open `http://localhost:8501`.
2. In **Cameras**, add or select the camera. Stop it before changing its settings.
3. Open **Restricted zone and fall checks**, select **Use teammate trained CNN–LSTM (falls and fighting)**, and click **Save scene rules**.
4. Start the camera. The model processes poses locally. It keeps a separate pose history for each tracked person and waits for 30 reliable poses before displaying class scores.
5. Enable the dashboard's live alert sound. A top fall/fight score of at least 0.8 with a 0.1 margin over the next class in two consecutive overlapping windows creates a review candidate and feeds the alert. Review/acknowledgement still happens in RoadWatch.

The dashboard exposes the three per-person scores, reliable-pose count, current status and elapsed window length. They are model scores, not measured accuracy. If the separate MoveNet worker fails, it reports that analysis is unavailable; RoadWatch's other branches continue. Stop and restart the camera after a worker failure or after changing this setting.

The saved-video smoke command is `.\scripts\run_teammate_live_check.ps1`; it runs one local clip through the complete pretrained stack and writes a diagnostic report. It is not an accuracy evaluation. It was not run during this turn. The project intentionally keeps the teammate option under the camera's explicit settings rather than claiming the result is already calibrated for RoadWatch.

## Integration caveats

1. **Accuracy evidence:** `src/hooks/use-dashboard-data.tsx` calculates a value named `accuracy` as the average saved anomaly score multiplied by 100. That is confidence, not correctness against labels. A separate benchmark utility does implement confusion-based metrics, but no completed benchmark/test report is included. The user's reported 80% result remains unverified; it might come from a separate evaluation.
2. **People identity and pose quality:** the live adapter associates MoveNet poses with ByteTrack IDs and maintains per-camera histories. Occlusion, tracking switches and low-confidence joints can still affect a sequence; the live scores and alerts need labelled camera evaluation.
3. **Input cadence:** training extraction defaults to every third source frame, while the live camera is sampled at its own processing cadence. A 30-pose window can therefore cover a different time span. The dashboard shows the elapsed window duration; confirm the teammate's exact training sampling settings before interpreting timing or tuning thresholds.
4. **Evaluation tooling:** the upstream `src/training/evaluate.py` declares two class names, whereas the shipped checkpoint has three. Reconcile that mapping before using it to reproduce a report. Keep original recordings separate across training and test splits, including renamed or derived copies.

## Next steps

1. Obtain the checkpoint's `test_evaluation.json`, `split.json`, test labels/source recording IDs, actual extraction/sampling settings and class-wise confusion matrix from the teammate. Confirm reuse/attribution expectations; the README says academic project and does not supply a standard license.
2. Run the saved-video integration smoke, then evaluate labelled independent fall/non-fall and fight/non-fight clips using this exact live input path. Report class-wise recall, false alerts and latency. Do not tune thresholds on held-out test clips.
3. Crowd-risk validation and the separate traffic training pilot still require suitable labelled data. This model does not detect accidents, stalled/wrong-way vehicles or stampede risk, and does not provide a calibrated probability for its scores.
