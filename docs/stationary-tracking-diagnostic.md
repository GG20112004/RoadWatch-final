# Stationary tracking diagnosis — October 13, 2026

Later check: [eight previously consumed traffic recordings](tracker-overlap-check.md) show better experimental retention but more unmatched outputs and some difficult-scene identity regressions. The default live tracker remains active; the promising one-car result below is not sufficient for adoption. All 164 tests pass.

## What improved

The source-labelled car, whose identity Gowri confirmed in the highlighted review image, has a **suspected breakdown** interpretation. The ten-second stationary reference remains unknown. An isolated box-overlap association experiment now matches that target in **29/34** source-labelled observations under one tracking ID, compared with **11/34** for the current tracker. Its largest usable stationary timer is **7.614 seconds**, below the unchanged ten-second warning requirement. No variant produces a verified target warning.

This is improved association on one development excerpt, not general accuracy or a confirmed mechanical breakdown. Both reviewed normal-road controls stay quiet with default, lower-activation and overlap-based trackers. These reused development controls do not establish identity-switch performance or an independent false-alarm rate. The experiment remains **offline**; live camera workers still use the unchanged `SceneTracker`.

## Cause and comparisons

Raw YOLOv8n detections already match the target box at IoU ≥0.5 in 32/34 sampled observations. Much of the loss happens during tracking. Inspection of the installed Ultralytics ByteTrack implementation showed that new unconfirmed tracks use a cost threshold of 0.7. With score fusion enabled, cost is `1 − box IoU × detection confidence`. A later-appearing detection with confidence below 0.3 cannot pass that confirmation gate even at perfect overlap. This contributes to delayed confirmation of this weakly scored car.

| Offline variant | Raw target matches | Tracked target matches | Longest target timer | Verified target warnings |
|---|---:|---:|---:|---:|
| Current tracker, input 640 | 32/34 | 11/34 | 3.507s | 0 |
| Current tracker, input 1280 | 21/34 | 7/34, two IDs | 1.303s | 0 |
| Input 640, activation 0.15, score fusion on | 32/34 | 8/34 | 2.505s | 0 |
| Input 640, activation 0.25, score fusion off | 32/34 | 29/34, one ID | 7.614s | 0 |

The larger input and lower activation threshold were rejected for this diagnostic. Disabling score fusion changes association rather than lowering the detector or stationary alert threshold. The original model, confidence 0.1, NMS IoU 0.7, ten-second wait, movement tolerance 0.012 and reviewed road area are unchanged. Default target tracks reproduce the saved baseline. Experimental tracker settings live in a separate subclass and survive its own resets without altering the default class.

The timer measures staying within an image-displacement tolerance, not literally zero physical movement. Missing observations, leaving the selected area or exceeding the tolerance reset it. The reported 7.614s therefore does not prove an engine failure or justify changing the wait to force an alert. Publisher boxes are generated detections rather than manually verified ground truth.

## Review and reproduction

Restart the dashboard, open **Evaluation → Highway and crowd → Broken-down vehicle - moving example**, then expand **Offline stationary tracking comparison**. It shows the four variants and a source-target timer chart against the ten-second threshold. Gowri's confirmed vehicle identity and tentative incident interpretation are also visible. Changed report, publisher metadata or diagnostic code fingerprints hide stale comparisons.

```powershell
.\scripts\run_stationary_diagnostic.ps1
```

This reruns the target clip and both normal controls with the verified existing Python environment. It creates no camera session, live incident, evidence transaction, sound or external request. Numeric traces and provenance are saved to `storage/traffic_diagnostics/stationary-detection-comparison.json`; the production video report is preserved. No training was performed.

All **161 Python tests passed**. New behavior checks cover retention of a weak later-appearing vehicle, rejection of a single-frame object, reset settings and preservation of default tracking. Actual-data Streamlit AppTest verified the observer note, comparison table, timer chart and unresolved-target message.

Next evaluate overlap-based association on adjacent/crossing vehicles, occlusion, tracking switches and people before considering any live adoption. Obtain a genuine continuously stopped road positive and queue/parking controls, and freeze choices before testing separate original recordings. One improved tracked subject and two quiet controls are insufficient to select a production tracker or claim anomaly accuracy.
