# Stationary vehicle source audit — October 13, 2026

Later update: Gowri confirmed the highlighted source vehicle and recorded a suspected-breakdown interpretation; the ten-second stationary label remains unknown. [Tracking diagnosis](stationary-tracking-diagnostic.md) improves experimental target retention to 29/34 observations and a 7.614s timer, with no target warning. The experiment remains offline and all 161 tests pass. The default-source audit below remains valid.

## Result and scope

The five previous stationary warnings in `ota-stationary-01` did **not** associate with the vehicle labelled as broken down. The draft rectangle included background vehicles around the parking area. A reviewed road rectangle removes all five warnings in this development excerpt, with the existing ten-second wait and movement tolerance unchanged. The source-labelled target still has no verified stationary warning. This is an area correction and a measured limitation, **not successful breakdown detection or general false-alarm accuracy**.

The two previously reviewed normal-road videos remain quiet. All 12 saved videos completed again: **4,424 decoded frames, 644 inference observations and three coordinate-only event evidence files with verified hashes**. The source-backed wrong-way vehicle still confirms at 15.728s. Crowd counts are unchanged; offline comparisons were refreshed against the new report. No live camera settings, model weights, production incident rows, browser siren or external dispatch were changed.

## Publisher reference and object checks

The [Overhead Traffic Anomalies source](https://huggingface.co/datasets/starwit/overhead-traffic-anomalies) provides timestamped video frames, tracked detections and anomaly annotations. The pinned release is `a850526f75efb820361b552c1409c3dd0c78a75c`, attributed to H. Lichtenberg, Starwit Technologies GmbH, 2025, using Carmel, Indiana footage, under CC BY-NC-SA 4.0. Its example describes a broken-down vehicle being moved by people. Category 25 is broader than a vehicle satisfying a continuous stationary timer.

The reviewed source target is object `2c709415f4d239a4a323c7464ee44590` in `RangelineSMedicalDr`, annotated from 1729783866623 to 1729784232478 ms. The saved excerpt covers about 24.74 seconds near the beginning of that episode. Its original clip SHA-256 remains `30e0dfe57d9f2aebea673a8f551ca4fdd6dad5ce31385505f7aac76afde7eb94`; original capture-clock SHA-256 remains `bc65e38365359ae0912003847ecb58c646408609a827d738432dcd288c6f6078`. Preview encoding, source video and prior reviews were not replaced.

A bounded publisher-metadata extraction transferred **1,442,718 bytes**, rather than downloading its multi-gigabyte detection file. The audit aligns each replay sample with the original capture clock within 25 ms and compares normalised vehicle boxes with the publisher target. To support a candidate, its confirmation box must have IoU ≥0.5 with that target, at least three target matches must occur in its confirmation window, at least 60% of available comparisons must match, and confirmation must fall inside the publisher annotation. These checks establish conditional source-object association, not mechanical cause, manually labelled detection accuracy or complete identity continuity.

The target is present in the publisher detections at **34 sampled times**, but our object detector matches it at only **11**, all under RoadWatch track `1:74`, around 9.3–12.8 seconds. That is about 3.5 seconds of usable target tracking, insufficient for a ten-second timer. The source target also moves through the road; identifying a disabled car being pushed requires more than stationary coordinates. The earlier five warnings belonged to other/background boxes; **zero** meet the target-association criteria.

A separate 30-second metadata check 170 seconds later transferred **2,098,078 bytes** and found no occurrences of the annotated target ID. The pinned annotation inventories for all three scenes contain only this one category-25 annotation. No additional video interval was downloaded, because extending this source without visible target support would not supply a trustworthy positive. The later metadata and label inventory are retained for audit, not assigned new RoadWatch reference labels.

## Area and reference changes

The original draft was `[0.74, 0.27, 0.89, 0.45]`. Whole-excerpt visual inspection and the publisher trajectory support the right-hand road approach `[0.74, 0.38, 0.92, 0.52]`, excluding the upper parking-background boxes. The prior draft and its provenance are retained in the manifest's `configuration_history`.

| Development check | Earlier draft | Reviewed road area |
|---|---:|---:|
| Stationary candidate warnings in this excerpt | 5 | 0 |
| Candidates supported on the publisher target | 0 | 0 |
| Existing normal-road controls with warnings | 0/2 | 0/2 |
| Stationary wait | 10s | 10s |
| Movement tolerance | 0.012 image diagonals | 0.012 image diagonals |

The area review is recorded explicitly as **AI-assisted source trajectory and whole-excerpt visual review**. The narrow stationary-behaviour reference label remains **unknown**. A quiet prediction on this source-labelled breakdown is not scored as a correct negative; the stationary metrics still contain only the two reviewed normal controls and no positive. No claim of 90%, or other general incident accuracy, follows from this check.

The dashboard entry is now **Broken-down vehicle - moving example** under **Evaluation → Highway and crowd**. It explains the difference between the source annotation and the timer, shows the corrected area, reports target matches, and warns that no stationary alert is verified on the labelled vehicle. Audit results are hidden when the report, source metadata or audit code fingerprints change.

## Reproduce and next validation

From the `road-surveillance` PowerShell terminal:

```powershell
.\scripts\run_traffic_evaluation.ps1
.\scripts\run_stationary_audit.ps1
.\scripts\run_crowd_comparison.ps1
```

Existing source preparation reuses verified files and preserves the saved corrected area. Refreshing all comparisons after replay keeps their report fingerprints current. Restart the dashboard to load changed modules.

Numeric records:

- `storage/traffic_diagnostics/ota-stationary-01-object-audit.json`: current target associations and candidate checks.
- `storage/traffic_diagnostics/stationary-before-area-object-audit.json` and `stationary-before-area-report.json`: preserved five-warning baseline.
- `data/evaluation/ota-positive-sources/ota-stationary-01-source-detections.json`: bounded publisher records for the original excerpt.
- `data/evaluation/ota-positive-sources/stationary-label-inventory.json`: pinned category-25 inventory across three scenes.

All **159 Python tests passed**, including candidate/source identity, annotation timing, track switches, missing target data, capture-clock alignment and stale-metadata display guards. A separate actual-data Streamlit AppTest verified the corrected area, playback element, unsupported-target warning, unknown label exclusion and refreshed crowd comparison. The three remaining event evidence hashes match.

Next obtain a source-backed or explicitly reviewed fixed-camera road example with a vehicle stationary continuously for more than the ten-second wait, plus ordinary junction queues, parking and occlusion controls. Keep separate original recordings for development and later frozen testing. A stationary timer alone cannot distinguish every queue, mechanical failure or slowly pushed disabled vehicle; its candidates continue to require review.
