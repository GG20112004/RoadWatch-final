# New traffic positives and crowd diagnosis — October 13, 2026

**Later stationary/crowd update:** [stationary target association](stationary-source-audit.md) rejects all five original warnings on the source-labelled target. The corrected saved road area is reviewed and quiet, but the narrow stationary label stays unknown because the disabled vehicle is being moved and is only briefly tracked. [Real staged-crowd checks](crowd-validation.md) are now available; neither crowd experiment is promoted. All 159 Python tests pass. Initial draft counts and instructions below are historical and do not establish successful breakdown recognition.

**Current update:** a [source/vehicle audit and new category-22 example](traffic-source-audit.md) supersede the initial wrong-way interpretation below. Three OTA examples are now prepared. The original category-23 case is excluded after its lane-direction review was invalidated and archived; the new roundabout case confirms the annotated vehicle at 15.728s. The crowd alternative is an offline experiment, with no real positive crowd result yet. All 148 Python tests passed.

Two new source examples are prepared under **Evaluation → Highway and crowd**. Existing walking and normal-road reviews were preserved. These clips are from different recordings; they are not another request to review the original three videos.

## Source and preparation

The [Overhead Traffic Anomalies dataset](https://huggingface.co/datasets/starwit/overhead-traffic-anomalies) supplies timestamped overhead-camera frames, object IDs and event annotations, including wrong-way driving and broken-down vehicles. Attribution: H. Lichtenberg, Overhead Traffic Anomalies (OTA), Starwit Technologies GmbH, 2025, with source data from Carmel, Indiana. The release is CC BY-NC-SA 4.0; retain its attribution and terms in any permitted reuse. Publisher YOLO detections are not manually verified vehicle boxes for our detector.

Preparation pins source revision `a850526f75efb820361b552c1409c3dd0c78a75c` and requests only bounded HTTP byte ranges from the relevant JPEG TAR shards. It transferred 17,712,709 bytes for the sample preparation, rather than downloading the full collection. Source metadata, per-frame hashes and generated input-video hashes are retained in `data/evaluation/ota-positive-sources/`. Requests exceeding the 96 MiB bound, unhonored ranges and truncated responses fail. No archive paths are extracted to the filesystem.

| New dashboard entry | Publisher category | Original captured duration | Decoded frames | Inference samples |
| --- | --- | ---: | ---: | ---: |
| Wrong-way example (new) | Wrong-way driving, label 23 | 19.93s | 200 | 67 |
| Stationary vehicle example (new) | Broken-down vehicle, label 25 | 24.74s | 215 | 72 |

The source annotation identifies a vehicle and a time interval, not our selected lane or the exact instant of breakdown. The short stationary clip covers the beginning of a longer annotated episode. Review the vehicle, lane and observed stationary period before assigning a reference label. Unknown remains a valid choice.

Preview MP4s are encoded at nominal 10 FPS. The stationary source has irregular frame intervals, so its preview is shorter than its original capture interval. **Inference uses each frame's original capture timestamp**, not preview FPS. Clock files are fingerprinted, checked against every decoded frame, required to be increasing and consistent with source milliseconds, and rejected if capture gaps exceed 0.7s. The videos are unmodified scene inputs; saved event evidence still contains only coordinates on a blank background.

The source release calls these recordings `testdata`. We have inspected these two intervals and use them as **development examples**. They are consumed for development and cannot be claimed as our unseen test set. Source groups prevent the same camera/date recording from crossing RoadWatch splits.

## Initial replay and remaining review

All five videos completed decoding: the original 2,246 frames plus 415 new frames, and 404 inference samples total. In the new draft areas the wrong-way clip produced zero candidates, while the stationary clip produced five candidates across tracked objects. Candidate count is not the number of correctly detected publisher events. The new reference labels remain unknown and areas are draft, so neither clip contributes to accuracy, false-negative or true-positive counts yet. No thresholds or live policy were changed to force a positive result.

The earlier reviewed normal roads still give two correctly quiet negatives per road rule. Walking still gives one false crowd warning. All six coordinate-only evidence hashes in this replay verified. No source frames were added to evidence, no live incident rows or camera settings were changed, and no sound or external dispatch was invoked by the replay.

To review the new clips:

1. Refresh the running dashboard and open **Evaluation → Highway and crowd**.
2. Select **Wrong-way example (new)** and enable **Show original video for highway / crowd review**. The source white car crosses the lower side of the roundabout from left to right; the draft expected lane direction is **Left**. Check the whole video and selected lane against the road layout.
3. Save a reference label for **Vehicle moving against the selected lane direction** only if it matches what you observed in that area. Leave uncertain or disabled behaviours unknown. Enter reviewer/notes and confirm the whole-video/area review before saving.
4. Review **Stationary vehicle example (new)** separately. The source-annotated vehicle is near the right side of the roundabout; a draft area excludes most junction and parking traffic. Confirm its stationary interval in the selected moving lane. A source breakdown annotation does not imply that every vehicle waiting here is stalled.
5. Run `.\scripts\run_traffic_evaluation.ps1` after saving the new reviews. Existing reviews do not need repeating. The command has already run with draft configurations; the next run will use the saved new labels and areas.

`.\scripts\prepare_traffic_positives.ps1` reuses fingerprinted cached inputs and adds only missing entries. A repeat run left the manifest byte-for-byte unchanged.

## Why normal walking triggered the crowd alarm

The latest saved false warning confirms at 13.76s, with an index of 77.9 and a clip peak of 81.3. Its reason reports 11 tracked people, full count load, approximately 82% motion disagreement and zero positive count growth. The current equation is `45 × count load + 40 × global motion disagreement + 15 × growth`. Count supplies 45 points and opposing directions supply about 33 more, enough to exceed the configured 70-point alarm index for two seconds.

The disagreement term uses cancellation of global velocity vectors. Two ordinary streams walking in opposite directions can cancel even when no dangerous interaction occurs. This explains the failure mechanism; it does not prove an alternative crowd method works. Numeric diagnosis: `storage/traffic_diagnostics/crowd-false-warning.json`.

A useful next experiment is to compare local interactions and sudden collective motion against the global cancellation term, using independently labelled ordinary counterflow and crowd-escape examples. Positive crowd footage is still missing here. Count, direction diversity, escape behaviour and physical crush risk require separate interpretation. Raising the threshold to hide this one failure would not establish general accuracy. The live rule and continuous alarm remain unchanged during data preparation.

## Verification

All **141 Python tests passed**, including five new checks for original-clock confirmation, timestamp integrity/order/count, capture cleanup, safe partial TAR headers and bounded/unhonored range rejection. Both new dashboard video previews rendered without exceptions; source annotations and pending-review states were visible. Repeated preparation preserved every existing review. Model weights were unchanged; no training occurred in this stage.

## Subsequent wrong-way correction

The initial miss is now diagnosed and corrected: the draft area began below the white car's tracked path, leaving only three usable observations in its final 0.603s. The corrected lower-roundabout area produces one warning at 16.527s without changing direction, thresholds or tracking. Both reviewed road negatives remain quiet; all 142 tests pass and seven replay evidence hashes verify. New labels still await review, and the crowd false warning remains unresolved. See [the cause, regression and current results](wrong-way-fix.md).
