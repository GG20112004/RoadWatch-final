# Teammate sampling and pose continuity comparison — October 13, 2026

## Experiment

The same four previously reviewed development videos are decoded completely at two sampling schedules: the current requested 3.2 FPS (rounded to an integer source-frame stride), and exactly every third source frame. The latter is the default in the teammate snapshot's `src/training/extract_poses.py`. It is **not a confirmed extraction setting for the shipped checkpoint**. At 25 FPS the schedules produce 3.125 versus 8.333 observations per second; at 30 FPS they produce 3.333 versus 10.

Each clip/schedule has fresh tracking and human histories. Both use the unchanged default object detector/ByteTrack settings, genuine local MoveNet inference, the pinned trained CNN–LSTM weights, independent 30-pose person histories, shoulder/hip and confidence requirements, and score 0.8/margin 0.1/two-window confirmation. The existing full inference path also runs its separate detectors, but this report scores only the optional teammate branch. Current-cadence aggregate results must reproduce the saved original evaluation; failure aborts the comparison. Source, checkpoint, training/evaluation code and original report fingerprints are verified before and after the run.

This changes the sampling cadence of the whole tracked-human input branch, not just the LSTM. ByteTrack's six-observation buffer is unchanged, so its duration in seconds differs between schedules. Any improvement cannot be attributed to temporal classifier compatibility alone. Offline wall time includes decoding and other inference work; source sampling FPS is not achieved live processing FPS. The project tests were run alongside part of this diagnostic, so wall throughput is a descriptive run measurement, not an isolated performance benchmark.

The offline subclass observes the raw extractor output and then uses the actual existing pose matcher and history updater. It records the first failed gate for each MoveNet row, including unused low-score output slots. An assertion ensures its diagnostic accepted IDs agree with the actual matcher. Nonempty-history resets distinguish a rejected pose on a still-returned tracked person from a track no longer returned. Neither category proves an identity switch or its cause. Global sampling gaps are counted separately. No live camera settings or gate code is modified.

## Training-script differences

Upstream extraction accepts at least eight reliable joints across all 17 joints, chooses the highest-confidence person in each retained frame and omits failed frames. `prepare_sequences.py` slices retained poses without checking identity or temporal gaps. Event timestamps optionally select fall intervals, but do not enforce continuous identity. RoadWatch instead requires reliable body joints and both shoulders/hips, associates to a tracked person without ambiguous overlap, and clears a person's history on missing input. Copying upstream frame omission could create sequences with hidden gaps or mixed people. This experiment changes only the sampling schedule; it does not compress missing observations or relax person continuity.

## Results and decision

All eight full-video replays completed: **20,240 decoded frames and 4,515 sampled inference frames**, representing four original development inputs replayed twice. All four current-cadence aggregate results reproduce the original evaluation. They are not eight independent recordings or 249 independently labelled positive examples.

| Video | Current scored windows | Every-third-frame scored windows | Longest reliable run, current → faster | Current → faster fight candidates |
|---|---:|---:|---:|---:|
| Walking | 0 | 0 | 8 → 23 | 0 → 0 |
| Highway traffic | 0 | 0 | 0 → 0 | 0 → 0 |
| Busy traffic | 0 | 0 | 0 → 0 | 0 → 0 |
| Fight compilation | 2 | 249 | 30 → 30 | 0 → 0 |

The faster fight replay's scored windows span **2.9 seconds**, versus **8.7 seconds** at the current cadence. Its highest fighting score is **0.463526**, versus 0.459610; no score reaches the unchanged 0.8 gate. No fight or fall candidate is created in either schedule. Faster sampling substantially improves window availability in the demo but does not solve the missed fight alert. The negative controls still lack usable score pairs, and fall labels remain unknown, so no new accuracy, specificity or fall-correctness claim is made.

The 249 scored windows come from ten reported track IDs across approximately 109.3–214.7s. They overlap heavily; their people identities and actor involvement are not independently verified. Higher coverage is a prerequisite for evaluation, not evidence that the model correctly recognises the incidents.

In the faster fight replay, the first-failed gate counts include 117 rows with too few body joints, 21 with missing reliable shoulders/hips, 17 with no tracked-box match, and 23 with ambiguous matches. There are 264 resets when a previously accumulating person's track is returned but no acceptable pose matches, versus 17 when the track is no longer returned. The walking control similarly has 27 versus one history resets and never reaches 30. These counts identify input-continuity obstacles; they do not prove every returned track contains a visible, valid full-body pose. Low-person-score slots dominate raw output counts and include unused MoveNet slots, so their fraction is not a human detection error rate.

**Decision: keep this change offline.** Next compare input quality on clear full-body, single-scene human examples and obtain actor/event labels, fall positives/non-falls and the checkpoint's actual extraction/test records. Do not lower a threshold on this one compilation or bridge arbitrary missing poses to force windows. The existing standalone fight detector and live camera cadence remain unchanged.

## Scope and reproduction

These recordings were consumed earlier and are development examples, not independent test data. The fight-positive source demo is a 262-second multi-scene compilation with no actor-specific/event-time reference. A scored track is not automatically the fighting actor. Fall labels remain unknown; a no-fight or no-accident review cannot establish no fall. Raw class scores and improved window availability are not accuracy measurements. No threshold is selected from this compilation.

```powershell
.\scripts\run_teammate_cadence_check.ps1
```

The comparison is saved separately to `storage/teammate_evaluation/cadence-comparison.json`; the original `latest.json`, reviews and production incident database are preserved. Open **Evaluation → Teammate falls and fights → Offline sampling comparison and pose losses** after restarting the dashboard. Tables show actual rates, scored windows, candidates and per-gate/reset counts, with pose-history traces and class values. Changed review/source/model/code bytes hide stale results. No training, camera capture, siren or external dispatch is invoked.

All **171 Python tests passed**, including four new checks for exact source-frame cadence, ambiguous competing poses, missing hips, disagreement with the real matcher, pose-loss versus track-loss resets, and incomplete decoding. Generated numbers in these tests validate software behaviour, not detection accuracy.

Actual-data Streamlit AppTest also verified all eight comparison rows, the 251 combined current/faster scored fight-demo windows, unchanged original evaluation visibility, and fall/cadence uncertainty messages. A changed-code digest was simulated in memory; the comparison hid stale data without modifying source files.
