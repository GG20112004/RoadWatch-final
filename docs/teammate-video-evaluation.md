# Teammate human-branch video evaluation — October 13, 2026

Later update: [a separate cadence comparison](teammate-cadence-comparison.md) reproduces this original result, then increases the demo's scored windows to 249 at every-third-frame sampling. Its maximum fighting score remains below 0.464 and no alert occurs. The experiment stays offline; the original report and results below are preserved.

## Completed check

The optional MoveNet → tracked-person pose history → teammate pose CNN–LSTM branch ran on four previously reviewed saved videos. All **10,120 frames decoded**, with **1,140 sampled inference frames**. Its original weights, default tracker, pose-quality requirements, 30-pose history, score threshold 0.8, margin 0.1 and two-window confirmation were unchanged. No camera, source-frame recording, production incident write, browser sound or external request was invoked.

Existing fight labels were reused without changing Gowri's reviews: one positive source demo and three negative controls. Their fall labels were not supplied, so **all fall references remain unknown**. The positive demo is a 262-second compilation; it is one original source group, not hundreds of independent clips or a held-out test. Pretrained training overlap is unknown.

| Video | Fight reference | Decoded frames | Sampled frames | Longest reliable pose run | Scored person windows | Human-branch fight result |
|---|---|---:|---:|---:|---:|---|
| Walking | No fight | 433 | 55 | 8 | 0 | Unavailable |
| Highway traffic | No fight | 538 | 68 | 0 | 0 | Unavailable |
| Busy traffic | No fight | 1,275 | 142 | 0 | 0 | Unavailable |
| Upstream fight demo | Fight | 7,874 | 875 | 30 | 2 | No candidate |

At a requested sampling rate of 3.2 FPS, actual rates are 3.125, 3.333 or 3.333 FPS depending on source cadence. Thirty poses cover about 8.7 seconds in the only scored windows. Tracking losses, pose quality, occlusion or ambiguous pose-to-box associations clear histories. No usable history means **unavailable analysis**, not normal behaviour or a correctly quiet negative. Videos without people also cannot validate the CNN–LSTM's no-fight classification.

## What the result means

The two scored windows occur at **214.2s and 214.5s**, for track `1:872`, and have an 8.7-second history. Their highest learned class is **fighting**, with scores about **0.459**. Normal is about 0.360 and fall about 0.181. Fighting does not reach the unchanged 0.8 alert threshold, and its margin over normal is just below 0.1. Thus the branch raises no candidate. These are uncalibrated softmax scores, not 45.9% accuracy or reliable event probabilities.

The alert pipeline misses the one reviewed fight positive. Only that clip has a usable adjacent scoring pair, so the three negatives are excluded from classifier/pipeline clip metrics rather than counted as successful quiet detections. Development counts are TP 0, FN 1, scored negative clips 0, excluded clips 3. **Overall accuracy and precision are not measurable from these inputs.** No fall metric can be measured because fall reference labels are unknown. The user's reported 80% result is neither independently reproduced nor disproved by this small pipeline check.

This is a whole input/tracking/pose/classifier/confirmation result, not an intrinsic classifier benchmark. The demo contains multiple scenes and lacks actor-specific or event-time labels; a person receiving a score is not automatically established as the fighting actor. Three spot checks around the scored interval show the same restaurant scene, but full identity and scene-boundary continuity are not independently verified. Sparse scoring coverage prevents a strong conclusion about the checkpoint itself.

The existing separate fight detector, accident model, traffic/crowd rules and live settings remain unchanged. The teammate branch remains an optional camera setting. No threshold was lowered to force a positive result, and no new weights were trained.

## Review and reproduce

Restart the dashboard, then open **Evaluation → Teammate falls and fights**. It shows clip references, unavailable decisions, pose-history graphs, scored class values and the operational miss. Saved results are hidden when source reviews, videos, model assets or evaluation code change.

```powershell
.\scripts\run_teammate_evaluation.ps1
```

The command uses the verified existing Python environment and isolated local MoveNet worker. Numeric results are saved to `storage/teammate_evaluation/latest.json`. Complete decoding and source/checkpoint fingerprints are checked. The old general accident/fight and traffic reports are not replaced.

All **167 Python tests passed**, including new checks that different people, missing scoring windows or sampling gaps cannot turn unavailable analysis into a correct quiet result; fall/fight candidates remain separate; truncated video cannot score negative. Actual-data Streamlit AppTest verified the new panel, missed-positive message, unavailable negatives and two scored windows.

## Next work

1. Confirm the checkpoint's actual training extraction cadence, quality/missing-pose treatment and saved source-file split/test report with the teammate. The upstream script default is every third frame; this replay follows the existing slower saved-video/live-style cadence, so temporal compatibility remains unconfirmed.
2. Diagnose valid-pose coverage and obtain clear single-scene, full-body human controls and labelled falls/fights. Keep actor identities and event intervals explicit; do not reuse vehicle-only or no-accident labels as fall labels.
3. Compare any preprocessing/cadence or input-coverage change offline first. Confidence calibration needs usable positive and negative examples. Freeze choices before testing independent recordings. Do not present generated pose fixtures, one source demo or average confidence as field accuracy.
