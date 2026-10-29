# Highway and crowd video evaluation — October 13, 2026

The three rules already existed. This stage adds a real saved-video evaluation route through the existing **YOLOv8n → class-separated ByteTrack → TrafficRules → alarm-message gate → coordinate-only evidence** pipeline. Accident/fight labels remain separate. No new weights were trained, no live camera settings were changed, and no real notifications were sent.

## Completed replay

The existing cached, fingerprinted walking and two traffic clips were reused; no new download was required. The full videos decoded successfully: **2,246 decoded frames**, with **265 object-inference samples**, on the RTX 5070 Laptop GPU. Sampling uses source frame numbers and declared FPS, at intervals of 0.32s for the 25 FPS clips and about 0.3003s for the 29.97 FPS clip. Processing took about 24 seconds, excluding model load. This is offline throughput, not live camera latency.

| Video | Sampled frames | Stationary candidates | Opposing-travel candidates | Crowd candidates |
| --- | ---: | ---: | ---: | ---: |
| Walking clip | 55 | Disabled | Disabled | 1 |
| Highway traffic | 68 | 0 | 0 | Disabled |
| Busy traffic | 142 | 0 | 0 | Disabled |

The walking clip's index peaked at **81.3**, with a crowd candidate confirmed at **13.76s** after sustained disagreement between tracked walking directions. One alarm-input message and one fingerprinted blank-canvas evidence file were produced in an isolated check directory. The replay did not play a sound. Gowri reviewed the whole clip as normal pedestrian traffic, so this candidate is a false crowd warning against the saved reference label. It is not evidence of a stampede or a validated risk percentage. The development label can now help diagnose the heuristic.

The road clips produced no stationary or opposing-travel candidates under their reviewed areas and directions. Both were reviewed as normal for these behaviours, giving two correctly quiet negative clips for each road rule. This does not establish recall: these starters have no reviewed positive examples for either behaviour.

**All new reference labels start unknown, and all areas/directions start draft.** Earlier “no accident/no fight” labels were not copied to these classes. Every initial rule measurement is excluded from accuracy until the corresponding label and configuration are reviewed. Actual positive/negative anomaly accuracy remains unmeasured.

All three starter videos now have saved whole-video reviews. The latest replay gives **TN 2, FP 0, TP 0, FN 0** for stationary vehicles and the same counts for wrong-way travel. The walking clip gives **FP 1, TN 0, TP 0, FN 0** for crowd behaviour. The dashboard marks this false warning and shows confusion counts even when general accuracy is unmeasurable. No positive example has been scored for any of these rules. Disabled rules are excluded: road clips are not scored for crowd behaviour, and walking is not scored for stationary/wrong-way behaviour. Thresholds were not raised to hide the failure. More reviewed normal/positive footage is needed before revising and independently evaluating the crowd rule. These starter reviews do not need repeating unless labels or areas change.

Two additional source-labelled traffic clips are now prepared; see [new examples and crowd diagnosis](traffic-positive-examples.md). Their areas and reference labels are pending review, and they remain excluded from scoring. The original three reviews above are preserved.

## Review in the dashboard

1. Open **Evaluation → Highway and crowd**.
2. Select **Walking clip**, **Highway traffic** or **Busy traffic** and enable **Show original video for highway / crowd review**. Watch the whole video.
3. Check the rule options, camera stability and areas. For road rules select one moving lane and its expected image direction, excluding opposing lanes, parking and traffic-light queues. The yellow/blue grid previews the configuration without saving it.
4. Label each behaviour independently: stationary vehicle in that selected moving lane, travel against that selected direction, and crowd behaviour requiring review. Choose Unknown for ambiguity. A parked/queued stationary vehicle does not establish mechanical breakdown, and a crowd label cannot establish calibrated stampede likelihood.
5. Enter reviewer/notes, confirm whole-video and area review, then **Save highway / crowd review**.
6. Rerun the video check in a project terminal:

```powershell
.\scripts\run_traffic_evaluation.ps1
```

Preparation, all three starter reviews and the updated replay are complete. The command above is needed only after saving new labels/settings or changing evaluation inputs or logic. Stop active cameras before a replay to avoid competing for inference resources. The form affects only offline evaluation configuration, not the Cameras tab. It can retain known reference labels for a disabled rule, but that rule has no scored prediction until enabled and rerun.

The saved replay view shows candidate counts, alarm-input counts, index history and confirmation reasons. If source bytes, settings, labels, weights or evaluation logic change, its old results are hidden until rerun. Clip accuracy/precision/F1 require both scored positives and negatives; unknown labels, failed/incomplete reads, disabled rules, draft configuration and insufficient data are excluded. Crowd negatives require usable observations for at least 80% of samples after warm-up; label-dependent coverage is reported through the excluded counts. Vehicle negatives need enough duration for their configured confirmation wait. Missing detections are still possible; exclusion does not establish safety.

## Files and isolation

- `data/evaluation/traffic_rules_manifest.json`: separate source hashes, labels and per-video rule configuration.
- `storage/traffic_evaluation/latest.json`: latest results, coverage, source/model/code hashes and limitations.
- `storage/traffic_video_checks/<UTC-run>/report.json`: versioned run report.
- `storage/traffic_video_checks/<UTC-run>/storage/`: isolated SQLite candidates and coordinate-only GIF evidence. Records say **offline video replay** and use relative source-video time. They are not inserted into the live incident queue and do not dispatch responses.

Object inference retains the existing confidence floor 0.1, input size 640, NMS IoU 0.7 and 100-detection limit. Each video gets its own tracker, rule state and alert gate. It does not invoke accident/fight inference or conflate box overlap with collision. Source frames are processed in memory and not saved as output; the renderer receives numeric boxes.

The source videos preserve their existing Roboflow/Pexels provenance, hashes and development source groups. Source groups/duplicate bytes cannot cross splits. The object model is pinned to the existing multi-class checkpoint; camera capture, real concurrent streams, browser speaker audibility and field anomaly performance are outside this replay.

## Verification and remaining data

**136 Python tests passed**, including seven new checks for unknown/draft/short/disabled exclusion, reviewer/source integrity, split guards, stale reports, video-clock tracking, isolated evidence/alert inputs, truncated decode rejection and dashboard form/preview behavior. Existing alarm component Node.js checks passed for persistent playback, threshold-event triggering, duplicate/multi-camera suppression, silence/rearming, mute, live volume and paused-browser recovery. A controlled capture fixture checks a stationary-positive replay; it is a software fixture, not labelled real footage.

Next data work needs independently reviewed stationary-in-moving-lane and wrong-way examples, normal queues/parking/turns, and ordinary/dense/counterflow crowds. The false warning on the labelled walking clip is a useful development failure to investigate. Any revised rule should be frozen before testing new recordings. Do not present this crowd heuristic as a calibrated stampede predictor.
