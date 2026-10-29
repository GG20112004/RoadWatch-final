# Reserved vehicle test and tracking check — October 13, 2026

This stage compares the existing multi-class object detector with the expanded one-class vehicle candidate on a fixed sample from the **original UA-DETRAC test split**. It performs no training, threshold search, camera capture, source-frame preview, live installation or emergency notification. Numeric reports are separate from the incident database.

## Frozen sample

Source: [authors' UA-DETRAC page](https://sites.google.com/view/daweidu/projects/ua-detrac), using pinned version 2 of the [Kaggle mirror](https://www.kaggle.com/datasets/bratjay/ua-detrac-orig/data). Sequence names/weather were initially located through an external inventory, then verified against each file in the mirror's original **test annotation folder** and the XML's internal identity/weather attributes. All eight recordings are disjoint from the 16 development recordings, and exact image duplicates across development/test data are rejected.

| Weather | Original test recordings |
| --- | --- |
| Sunny | MVI_39031, MVI_39051 |
| Cloudy | MVI_39501, MVI_39511 |
| Night | MVI_40742, MVI_40743 |
| Rainy | MVI_40863, MVI_40864 |

Each recording supplies 40 evenly spaced annotated frames for detection, plus a centre block of 40 tracking observations spaced every eight annotated source-frame positions. The tracking timestamps use actual frame numbers at nominal 25 FPS. Blocks span about 12.5 seconds at 0.32-second intervals, approximating the live sampling cadence; they are not played in real time. Frames shared between roles are downloaded once. This produces **320 detection observations and 320 tracking observations**.

`data/detrac-holdout/protocol.json` pins the selected model/data/provenance hashes, thresholds, recording selection, image sizes and tracker settings **before reading test labels/images**. It refuses silent changes on rerun. The baseline detection confidence remains **0.3** and candidate confidence **0.5**, selected using training recordings in the previous stage. No test confidence grid is run.

Original sources, annotation/image fingerprints, exclusion regions and GT identities are saved separately under `data/detrac-holdout/`. Prepared inputs are original JPEGs; no black masking is used. Dense rainy XML annotations required raising the reader's bounded size limit to 32 MB; entity declarations remain rejected and the file size is checked before loading.

Preparation completed with **627 unique JPEGs**, eight XML files and **104,655,063 bytes (~105 MB)** of sources. A Windows destination-file lock interrupted receipt saving after downloads had completed. The downloader now retries atomic JSON replacement without truncating the previous complete log. For 585 completed JPEGs whose receipts had not been saved, recovery checked size, JPEG format, 960 × 540 dimensions and local SHA-256; these receipts explicitly say `recovered_completed_cache` and do not invent an original download timestamp or claim an independently supplied source checksum. Partial files are excluded. All images were subsequently checked against their saved hashes before inference.

## Completed results

Both models ran on the RTX 5070 Laptop GPU with the frozen thresholds. The 320 detection observations contain **3,742 retained vehicle boxes**, including 1,550 annotated occluded boxes.

| Reserved detection sample | Existing detector (confidence 0.3) | Candidate (confidence 0.5) |
| --- | ---: | ---: |
| Precision | 89.6% | 78.4% |
| Recall | 71.2% | 62.3% |
| F1 | 79.4% | 69.5% |
| Matched / unmatched / missed boxes | 2,666 / 311 / 1,076 | 2,333 / 642 / 1,409 |
| Annotated occluded-vehicle recall | 80.5% | 69.0% |

The candidate's held-out F1 is **9.9 percentage points lower**. Its small development improvement did not carry over to these recordings. Weather-specific F1 is existing/candidate: sunny 86.4%/88.7%, cloudy 69.5%/69.4%, night 91.7%/81.7%, and rainy 74.4%/57.9%. Rainy observations account for 1,844 of the 3,742 boxes, so the pooled result is weighted heavily toward those two rainy recordings. These measurements describe this sample, not all-weather field performance.

The separate 320 tracking observations contain 3,779 retained vehicle boxes:

| Short-block tracker diagnostic | Existing detector | Candidate |
| --- | ---: | ---: |
| Matched-observation precision | 89.9% | 72.6% |
| Matched-observation recall | 62.9% | 61.9% |
| Adjacent matched pairs retaining ID | 2,220 / 2,247 | 2,099 / 2,166 |
| Adjacent matched-ID changes | 27 | 67 |
| Visible missing returns | 19 | 54 |

The candidate has more unmatched track outputs and more observed identity changes. The adjacent comparison excludes missing matches; it must not be presented as overall tracking accuracy. Existing-detector recall is also incomplete, so retaining it does not establish deployment readiness.

**Decision: retain the current live detector; keep the candidate offline.** The new weights perform worse on the pooled reserved sample and cannot directly replace the multi-class people/vehicle branch. No model, confidence threshold, camera or production incident record was changed. Vehicle model and frozen protocol/manifest hashes were checked after evaluation. Do not retune thresholds on this test sample to erase the regression.

## Detection and tracking

Detection uses original images, matching IoU >=0.5, input size 640, NMS IoU 0.7 and a maximum of 100 predictions. All annotated vehicle types are pooled; COCO baseline car/motorcycle/bus/truck boxes are also pooled. GT matching precedes ignored-area exclusion, with >50% truncation targets excluded and unmatched boxes >50% inside the union of excluded areas ignored. This is the same local diagnostic as the development comparison, not official AP/PR-MOTA.

Tracking feeds predictions at confidence floor 0.1 into the existing `SceneTracker` and verifies its ByteTrack configuration: high/new threshold 0.25, low threshold 0.1, match threshold 0.8, track buffer 6 and fused scores. The baseline retains its separate COCO-category states. The one-class candidate uses one internal generic-vehicle association slot in this **offline check only**; live vehicle categories and person handling are not relabelled or replaced.

Tracker outputs are independently matched against XML vehicle boxes/IDs using the same one-to-one IoU rule. The report includes matched/unmatched/missed observations and **adjacent matched-ID changes**. A missed GT observation, absence from the retained labels, or a sampling gap breaks the adjacent comparison. A later match following a continuously visible missed observation is counted separately as a visible missing return.

Adjacent pair stability is the fraction of adjacent, GT-matched observation pairs that kept the same tracker ID. It can look high when difficult objects are missed; read it together with matched-observation recall. It is **not tracking accuracy, official ID switches, MOTA, IDF1, proof of identity or collision detection**. The short blocks cannot establish continuity over long videos or between cameras. Offline inference timing does not establish full live capture/pipeline performance.

## Compatibility and decision

The candidate has one class, `vehicle`; the current branch supports person, bicycle, car, motorcycle, bus and truck. The report explicitly checks this incompatibility. Any future use of the candidate requires a separate vehicle adapter that retains the people/pose pipeline and handles generic-vehicle categories, followed by real integration and performance testing. This check does not install a model automatically.

Eight original test recordings are consumed for this frozen comparison. The other **32 original test recordings remain reserved**. Future tuning must treat these eight as seen and cannot continue describing them as an untouched final test. Two recordings per weather and correlated frames are too little to establish field reliability. Event-labelled clips remain necessary for accidents, stalled vehicles, wrong-way, fighting, falls and crowd risk; vehicle labels cannot measure those incidents.

## Files and rerun

The numeric result is `storage/detrac-holdout/report.json`, with pooled/recording/weather detection metrics, tracking observation metrics, source/code/model hashes and explicit limitations. Model files, live settings and the production incident database remain unchanged.

The commands below are for optional reruns; preparation and evaluation are performed here as part of this stage:

```powershell
# Reproduce the frozen comparison from the saved test sample.
.\scripts\run_detrac_holdout.ps1 -SkipDownload

# Reuse verified cached sources and finish any missing downloads, then evaluate.
.\scripts\run_detrac_holdout.ps1
```

There is no training switch in this wrapper. It uses the existing verified GPU Python environment regardless of VS Code's activated environment. Six new focused checks cover sample selection, recording/byte/duplicate guards, adjacent identity changes, gap/missing/absent-label semantics, interrupted-cache recovery and atomic receipt-save retries. Together with the previous vehicle checks and existing scene/tracker/routing checks, 25 focused tests passed. The previous full-suite result was 123 passing tests before this stage.
