# Crowd escape development checks — October 13, 2026

## Added footage and reference review

Six new saved-video inputs use the [University of Minnesota crowd demonstration](https://mha.cs.umn.edu/proj_events.shtml#crowd), downloaded from its [official movie directory](https://mha.cs.umn.edu/Movies/). The university describes unusual crowd activity such as running together and dispersing. These are staged group escapes, **not confirmed stampedes, crowd crush, or physical-density annotations**.

The original `Crowd-Activity-All.avi` is 24,821,310 bytes, 7,739 frames, 320×240 at 30 FPS. Pinned SHA-256: `9ca315dc099a98ada2fb5b34138f354768ff3fed440f7c18bf81c7759668def7`. Downloads verify TLS, declared size, bounded response bytes and the final fingerprint. Cached originals are reused. Local research inputs are ignored by Git; no redistribution licence is asserted.

The six H.264 excerpts are 320×216 at 30 FPS. A uniform top-24-pixel crop removes the publisher's warning caption from both normal and escape inputs. Source intervals were selected and visually reviewed before detector replay. Labels are explicitly **AI-assisted source/visual reviews**, not reviews submitted by Gowri, official frame-level benchmark labels or a blind test. No existing review was replaced. All six excerpts share one original source group and are development inputs; cropping scenes does not create independent test recordings.

| Dashboard video | Original interval, seconds | Reference | Escape onset in excerpt |
|---|---:|---|---:|
| Crowd lawn — normal walking | 0–12 | Normal | — |
| Crowd lawn — escape | 12–20.5 | Staged escape | 4–5s |
| Crowd hall — normal walking | 52–57.5 | Normal | — |
| Crowd hall — escape | 57.5–66.5 | Staged escape | 1–2.5s |
| Crowd plaza — normal walking | 214–223 | Normal | — |
| Crowd plaza — escape | 223–231.5 | Staged escape | 4–5s |

Onset bounds reflect coarse visual uncertainty. A warning before the earliest onset is a false early warning, one between the bounds is reported as uncertain, and only a warning after the latest onset and before the interval ends is counted as a definite escape-window warning. Insufficient tracking still counts as an operational miss. This avoids crediting an ordinary-walking warning anywhere in a positive clip as successful escape detection.

## Real-video results

The complete replay now covers **12 videos, 4,424 decoded frames and 644 object-inference observations**. The existing pretrained YOLOv8n object model and live traffic rules were unchanged. The two normal road controls remain quiet and the source-backed wrong-direction car still confirms at 15.728s. The stationary vehicle case remains exploratory pending its reference review.

Crowd comparison uses four normal controls (the earlier walking clip plus three UMN normal excerpts) and three staged escapes. The UMN controls and escapes belong to one compilation.

| Rule | Definite escape windows warned | Escape windows without definite warning | Warnings within uncertain onset | Normal / early false warnings |
|---|---:|---:|---:|---:|
| Current crowd rule | 0/3 | 3 | 0 | 2 |
| Axial-direction experiment, offline | 0/3 | 3 | 1 | 2 |
| Optical-flow motion-burst experiment, offline | 1/3 | 2 | 0 | 0* |

\* Motion thresholds are calibrated using these same normal controls. Zero false warnings on calibration clips is **not independent evidence of a low false-alarm rate**. These small development counts are not general accuracy, stampede probability, or a published benchmark score.

The current rule falsely warns on normal walking at 13.76s and normal plaza activity at 3.9s. Fast escape can preserve a shared direction while people leave the frame and tracking IDs fragment. Count, motion-history coverage and the two-second confirmation then prevent a warning. Escape videos with insufficient coverage are excluded from primary clip-accuracy metrics, but the timing comparison and dashboard explicitly expose all three missed escape windows.

The axial variant removes the walking false warning but introduces a lawn-normal false warning at 9s; the plaza false warning remains at 4.5s. Its lawn-escape warning at 4.2s falls within the uncertain 4–5s onset bounds. This variant is **not promoted**.

## Motion-burst experiment

The second offline experiment estimates Farneback optical flow between native adjacent frames. It measures motion inside previous person boxes, subtracts median background drift, uses a high motion quantile per body box, then takes the group median normalised by body height. It does not require stable person identities or eight track observations. Large background displacement, shot transitions and insufficient boxes produce unavailable motion rather than a reassuring zero.

Before examining positive results, the development policy was set to:

- Scene threshold: three times the normal control's 90th-percentile motion, with a minimum of 0.7 body heights/second.
- At least eight people observed during the previous 0.7 seconds.
- Above-threshold group motion continuously for 0.6 seconds.
- One candidate per episode, with three seconds clear before rearming; missing motion or a sampling gap interrupts confirmation.

The hall escape confirms at **2.733s** in its excerpt, after the latest reviewed onset (2.5s). Lawn and plaza escapes remain missed: motion exceeds their thresholds for only nine and four native frames respectively, too briefly for confirmation. No positive-result threshold adjustment was made. This is image motion, not physical running speed, density, injury or a calibrated risk percentage.

The experiment is saved separately and **does not run in live camera workers, create live incidents, play the browser siren, or dispatch alerts**. Neither model weights nor the live crowd policy were replaced. Future work requires independent normal scenes, dense queues, counterflow, sports/dancing, illumination and camera-motion controls, plus further escape examples. Freeze a candidate policy before testing on separate original recordings. A density estimator and camera/ground calibration would be needed to investigate physical crowd pressure; staged running alone cannot establish it.

## Review and reproduce

Restart the dashboard to load changed Python modules. Open **Evaluation → Highway and crowd**, then select any **Crowd lawn / hall / plaza** video. The excerpt plays directly. Escape inputs show the reviewed onset bounds and an explicit current-rule miss. Expand **Offline crowd experiments — development results** to see comparison counts and the selected video's motion/threshold chart. Old comparisons are hidden if the source report or their code fingerprints change.

From the `road-surveillance` PowerShell terminal:

```powershell
# Reuses the pinned source, excerpts and saved reviews.
.\scripts\prepare_crowd_examples.ps1

# Fresh object detection, tracking and rule replay; no training.
.\scripts\run_traffic_evaluation.ps1

# Both offline comparisons, using the verified existing Python environment.
.\scripts\run_crowd_comparison.ps1
```

Saved numeric results:

- `storage/traffic_evaluation/latest.json`: all 12 video results and coordinate-only candidate evidence.
- `storage/traffic_diagnostics/crowd-motion-comparison.json`: current versus axial rules and reviewed event timing.
- `storage/traffic_diagnostics/crowd-motion-burst-comparison.json`: native-frame flow, calibration, timings and code/source fingerprints.
- `data/evaluation/umn-sources/`: pinned original and excerpt receipts.

All **155 Python tests passed**, including bounded downloads, source grouping/review preservation, uncertain/early event timing, motion continuity, missing data, duplicate suppression and capture cleanup. Repeating preparation reused every excerpt and added no duplicate entries. The six new dashboard entries also passed Streamlit AppTest for preview rendering, comparison display and explicit missed-window messages. No physical webcam, real sound or emergency service was invoked by these offline checks.
