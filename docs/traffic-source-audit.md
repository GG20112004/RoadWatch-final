# Traffic source audit and continuous wrong-way movement — October 13, 2026

## Correction to the earlier interpretation

The original OTA example uses publisher category **23: wrong side of the road**. Category **22** specifically describes short wrong-direction driving in a roundabout. These definitions come from the [pinned publisher dictionary](https://huggingface.co/datasets/starwit/overhead-traffic-anomalies/blob/a850526f75efb820361b552c1409c3dd0c78a75c/event_labels.txt). [Indiana's roundabout guidance](https://www.in.gov/indot/files/RB_Brochure.pdf) describes counterclockwise circulation. In these camera views, that circulation projects rightward along the selected lower arcs.

The earlier broad Left setting therefore could flag ordinary circulation. The warning at 16.527s was an implementation/configuration result, not verified recognition of the publisher's wrong-side event. Twelve saved observations associate RoadWatch track `1:19` with the annotated source vehicle; identity association alone does not validate the chosen lane/direction. Its draft lower-arc direction is corrected to Right and produces no warning. The prior Gowri review is preserved in `review_history`, with the reason for invalidation. Revised settings and labels are unknown pending review. The other existing reviews were preserved. The dashboard calls this **Wrong-side-of-road example** and explains the distinction.

The source's original road-side anomaly is still not established by this simple directional rectangle. Avoid claiming it is now correctly detected or that its source annotation is necessarily wrong.

## New source-backed roundabout case

A new pinned category-22 interval was selected by its source label, before model replay: scene `RangelineSMedicalDr`, publisher object `b95176df8634329cafd54753b5124714`, requested interval 1729704635996–1729704657827 ms. Bounded preparation transferred **9,246,371 additional bytes**, reusing the first two source clips. Separate targeted publisher-metadata audits transferred about 4 MB rather than either multi-gigabyte metadata file. All original video/clock fingerprints remain unchanged. The new preview uses H.264; inference uses original source capture timestamps.

The new video has **188 frames**, **21.637s of original capture time**, and **63 inference observations**. A full-interval contact sheet and the complete publisher vehicle trajectory show the dark car approaching from the foreground, then moving left across the lower circulating lane around 13–17s. The reviewed central lane `[0.38, 0.42, 0.60, 0.56]` excludes approach/exit traffic; its expected direction is Right. The source-assisted reference is recorded explicitly as **AI-assisted annotation, trajectory and scene review**, not a human review or a blind test.

An initial broad area flagged an unrelated normal vehicle, track `1:2`, and missed the annotated vehicle. The vehicle association audit identified this error before the candidate was counted as success.

## Rule change and validation

The eight-observation sliding anchor imposed an unintended minimum opposing speed: the source car moved just under the distance threshold inside that short window, despite exceeding it over a longer continuous trajectory. Policy **traffic-rules-v2** keeps an anchor at the most recent expected-direction maximum for each continuous in-lane track. Missing observations, leaving the lane and gaps over 0.7s still reset continuity. Four observations spanning at least one second and 0.06 image diagonals remain required. A confirmed candidate stays latched and rearms only after sufficient expected-direction movement. Crowd logic is unchanged in the live policy.

The final replay flags **track `1:17` at 15.728s**, after 11 continuous observations spanning 3.506s. Seven observations in its confirmation interval match the publisher's annotated car at box IoU ≥0.5 (mean **0.670**), and confirmation falls inside the publisher event interval. This checks the target vehicle and timing, not just whether some warning exists in the video. Numeric association details are saved in `storage/traffic_diagnostics/ota-roundabout-wrong-way-01-object-audit.json`.

Both reviewed normal road videos remain quiet. The original wrong-side case remains excluded. Across all six clips, **2,849 frames** decoded and **467 inference samples** completed; all seven coordinate-only event evidence hashes verified. The wrong-way development measurements now contain **one detected positive and two correctly quiet negatives**. Three inspected development videos are insufficient to establish general accuracy, recall or field reliability. No reserved incident test set has been evaluated.

All **148 Python tests passed**, including slow opposing movement beyond eight observations, interruption/reset, rearming, corrected circulation direction, source clocks, dashboard stale-result guards and preview integrity. No weights were trained or replaced, live camera areas were not changed, and no sound or external dispatch was invoked by these replays. Restart the dashboard before testing the updated rule on a live camera so existing worker instances load the new code.

## Crowd comparison kept offline

Update: the later [six-excerpt crowd check](crowd-validation.md) supersedes the one-negative comparison below. Both current and axial rules miss all three definite escape windows and raise two normal/early warnings. A separate optical-flow motion-burst experiment warns during one escape; it also remains offline. Positive crowd development footage is now available, but independent stampede validation is still absent.

Saved replay samples now retain numeric tracked objects for reproducible motion diagnostics; no source pixels are added to event evidence. `python -m edge.check_crowd_motion` compares the current vector-cancellation measure with an experimental doubled-angle axial measure that treats aligned opposite streams as sharing a motion axis. Count/growth weights, coverage checks, configured threshold and the two-second confirmation are unchanged.

On the reviewed walking negative, the current policy gives one false crowd warning at 13.76s (peak 81.3). The experiment gives **no confirmed warning**, with peak 77.6; it does not stay above the threshold long enough to confirm. Generated tests cover benign counterflow and diverse motion. This is one development negative, not an accuracy result. Axial agreement can also hide opposed head-on motion, and no real positive crowd clip has been evaluated. Accordingly this experiment is **not connected to the live camera alarm**. The existing live crowd false-warning limitation remains. Numeric results: `storage/traffic_diagnostics/crowd-motion-comparison.json`.

## Where to see the new example

Refresh the dashboard and open **Evaluation → Highway and crowd → Wrong-direction roundabout example (new)**. Its preview, Right direction, source-assisted review provenance, saved index history and candidate time are available. Existing walking and normal-road reviews do not need repeating. Source preparation and preview commands reuse verified cached inputs.
