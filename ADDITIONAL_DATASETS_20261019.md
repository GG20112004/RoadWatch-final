# Additional dataset research and acquisition — 19 October 2026

Codex followed Gowri/Claude's request for public downloads without access forms, prioritising outdoor/fixed-camera footage. These are acquisition facts, not claims of scene-level visual review or detection accuracy. New raw data remain outside all RoadWatch training/test manifests. Original terms and publisher metadata are retained with each receipt. Code licences do not relicense underlying third-party footage.

## Acquired now

Sizes below are exact receipt payload totals, including retained annotations/terms; decimal MB = bytes / 1,000,000. Each receipt lists individual paths, URLs, sizes and SHA-256 hashes. ZIP subsets passed selected-member CRC/size checks; whole remote ZIPs were not downloaded or checksum-verified.

| Dataset and primary source | Download / size | Licence or terms verified | Camera and labels | Overlap / limits |
|---|---|---|---|---|
| [BEHAVE interactions](https://groups.inf.ed.ac.uk/vision/DATASETS/BEHAVEDATA/INTERACTIONS/) | `data/external/behave_outdoor/`; 8 AVI segments + 7 VIPER XML files, markup and author page; 115,928,183 bytes | Author explicitly permits research use with citation to BEHAVE publication; custom research permission, not a blanket CC/MIT licence | Fixed outdoor staged interactions, 640×480/25 fps; global frame start/end interaction labels including fighting and non-fight activities; incomplete VIPER boxes | All eight segments belong to **one original Clip1 recording**. Never split segments randomly across train/test. Existing checkpoint exposure unknown; dedicated staged actors still do not prove independence. |
| [MOT20](https://motchallenge.net/data/MOT20/) | `data/external/mot20_outdoor/`; MOT20-03/05 raw MP4s + original labels ZIP + terms; 140,155,911 bytes (full collection about 5 GB) | CC BY-NC-SA 3.0; preserve original source conditions | Outdoor fixed elevated night stadium exit / square; person tracking IDs and per-frame boxes | Crowd density/tracking controls, **not stampede-positive or calibrated crowd-crush risk labels**. Review MP4-to-GT frame alignment. Existing detector exposure unknown. Indoor sequences omitted. |
| [ACCIDENT benchmark](https://accidentbench.github.io/index.html), [publisher Kaggle](https://www.kaggle.com/datasets/picekl/accident) | `data/external/accident_benchmark_subset/`; 100 real MP4s, 20 each head-on/rear-end/sideswipe/single/t-bone + metadata; 239,225,591 bytes. Public v9 ZIP is 16,758,864,720 bytes; acquired bounded members only | Publisher declares CC BY-NC-SA 4.0; retained metadata and attribution requirements | Published real CCTV collection; CSV has collision type, accident frame/time, normalized event region, context and publisher split columns. Semantic YAML classes are **not** the five collision categories | **High overlap risk** with TAD/CADP/UCF and five consumed ACCIDENT previews. 100 source-distinct filename IDs selected; no synthetic videos. Individual camera suitability and perceptual duplicates still require review. No clean final-test claim. |
| [MERL Street Scene corrected release](https://zenodo.org/records/10870472) | `data/external/street_scene_subset/`; Test016 451, Test035 1,132 and Train043 200 original JPEGs; all 35 published GT files + README/metadata; 402,735,097 bytes. Full ZIP 48,975,796,813 bytes, not acquired | CC BY-SA 4.0, verified in release README and Zenodo metadata | One fixed elevated daytime street camera; 1,783 acquired frames. GT rows: `NNNNN.jpg T x_center y_center width height`; T = anomaly track ID, **not class** | Specific wrong-way/stall labels require visual review; no such positives claimed yet. Sequences share one camera; preserve original recording/capture groups. Upstream model exposure unknown. |

Four new sets total **898,044,782 bytes** of receipt payloads (about 0.90 GB), plus bounded compressed range cache; below the 25 GB new-download ceiling. No full 49 GB Street Scene or 17 GB ACCIDENT archive fallback occurred. Existing TAD extraction consumes additional disk but no new network transfer.

## Previously pending downloads completed

| Dataset | Result and terms | Labels / caution |
|---|---|---|
| [Outdoor RSU fall data](https://zenodo.org/records/18375218) | `data/external/road_falls/receipt.json`: 4 MOVs, 1,852,128,518 bytes; CC BY 4.0; all selected ZIP CRCs passed | Scenarios 1/2 fall/no-fall pairs, outdoor RSU; scenario 3 excluded as previously consumed. Paired recordings must remain grouped; exact onset ground truth not established. |
| [Overhead Traffic Anomalies](https://github.com/starwit/overhead-traffic-anomalies) | `data/external/ota/receipt.json`: 239 original JPEGs + 6 metadata files, 5,025,304 bytes; CC BY-NC-SA 4.0; pinned revision `a850526f75efb820361b552c1409c3dd0c78a75c` | Four new intervals: two category 22, two category 23. The only publisher category-25 stationary event was **already consumed**, so zero new stationary events are available. Scope marked complete explicitly, not padded with duplicates. Category 23 is not automatically reverse-motion ground truth. |

## Further sources screened; no download performed

Unknown means not verified, not an assertion that data do not exist. No gated forms were submitted or download restrictions bypassed.

| Name / primary URL | Terms and size known | Camera / labels | Decision / overlap |
|---|---|---|---|
| [MEVA](https://mevadata.org/), [public AWS listing](https://registry.opendata.aws/mevadata/) | CC BY 4.0; ground video ~516 GB/328 h, UAV ~26 GB/4.6 h; about 184 h annotated | Staged fixed RGB/IR, indoor/outdoor; 37 activities, KPF/YAML temporal labels and boxes | Public no-form S3, but full set exceeds budget. Deferred until a targeted outdoor activity subset is chosen. Dedicated actors; exact checkpoint overlap unknown. |
| [HVSD](https://data.mendeley.com/datasets/zdgmdg7p25/1), DOI 10.17632/zdgmdg7p25.1 | CC BY 4.0; Dataset.zip ~39.1 MB plus separate algorithm outputs | Highway/weather footage, boxes/IDs in algorithm results; manual incident GT not verified | Direct automated retrieval returned 403; no bypass. Lower priority vehicle/weather controls, not proven accident/wrong-way labels. Exposure unknown. |
| [UBI-Fights](http://socia-lab.di.ubi.pt/EventDetection/) | 1,000 videos (~80 h), 216 fight/784 normal; current bytes and downloadable payload licence **unknown** | Mixed indoor/outdoor web footage; frame-level fight labels described by authors | Not acquired: current payload/terms unverified and street filtering needed. High potential web-footage overlap. |
| [Violent Flows](https://www.openu.ac.il/home/hassner/data/violentflows/) | 246 short videos; bytes/current licence unknown; FTP password requested through form | YouTube crowd-violence binary labels | Gated; skipped. Crowd violence does not label crush/surge risk; high web overlap. |
| [XD-Violence](https://roc-ng.github.io/XD-Violence/) | 4,754 videos/217 h; current bytes and underlying video licence unverified | Movies/surveillance, six violence types, audio and weak labels | Not acquired: mixed scenes, copyright/terms and outdoor subset require checking. High potential inter-dataset overlap. |
| [PSCS-I](https://m4d.iti.gr/pscs-i-dataset/) | 6,475 minute videos, ~53.8 h; access form/custom predictive-use conditions, bytes unknown | Synthetic **indoor-only**, CCTV/body camera, frame/box/panoptic behavior labels | Excluded: gated and indoor-only. |
| [CAUCAFall publication](https://pmc.ncbi.nlm.nih.gov/articles/PMC9508401/) | Size/licence not investigated after scope rejection | Home indoor fixed IR, 10 people, five falls/five ADLs, frame labels | Excluded: indoor-only; “uncontrolled” does not mean outdoor. |
| [DoTA](https://github.com/MoonBlvd/Detection-of-Traffic-Anomaly) | 4,677 videos; size/licence not investigated after scope rejection | Ego/dashcam; temporal/spatial/category anomaly labels | Excluded: dashcam scope. Potential online crash overlap. |
| [DADA-2000 publication](https://arxiv.org/abs/1912.12148) | Current payload size/terms unknown | First-person driving accident/attention data | Excluded: dashcam scope. |
| [NTU CCTV-Fights](https://rose1.ntu.edu.sg/dataset/cctvFights/) | 1,000 videos/~8 h; request/account/release agreement, bytes unknown | CCTV/mobile fight footage with temporal GT | Gated: Gowri must request access. Check source overlap before any final test. |
| RWF-2000 | Author access request pending from Gowri; no download | Fight/non-fight | Existing model training-exposed: train/validation only, never final fight test. Same exclusion applies to SCFD and RLVS. |
| [HAJJv2](https://github.com/Baalza-Artifacts/HAJJv2_dataset/) | 18 videos described; current data download URL/licence/bytes not verified | Mixed outdoor/covered Hajj crowds; individual counterflow/running/standing etc. | No verified public payload acquired. Individual abnormal motion is not calibrated stampede probability. |
| [CADG](https://cadg24.github.io/home/) | Form and combination restrictions | Crowd anomaly data | Gated; skipped. |
| [UCF crowd segmentation](https://www.crcv.ucf.edu/data/crowd.php) | Underlying BBC/Getty permissions need checking; bytes unverified | Moving crowds/segmentation | Not acquired: not positive surge/crush GT and underlying rights unclear. |

AI City access remains unanswered; no additional contact or mirror was used. CADP annotations were acquired earlier but author-linked footage returns 404. No verified real crowd-crush/stampede-positive dataset was obtained here. Crowd-risk percentages must remain explicitly experimental/uncalibrated.

## Integrity, exclusions and next use

1. See `work/dataset_acquisition_20261018/followup-verification.json` for a fresh SHA-256/size audit and the frozen fight-test group-overlap audit. Retain `receipt.json` and publisher terms beside each raw set.
2. Claude owns deduplication, visual event verification and future new split assignment. Check DATASET_PLAN.md and all consumed sources before selecting test footage. New downloads are **not** authorised as clean test sets merely because their filenames differ.
3. TAD was safely extracted to `data/external/tad/extracted/TAD-benchmark/`; its separate extraction receipt covers 404 MP4s. Folder labels only: train 261 accident +111 normal; publisher test 16+16. No frame-level accident times or sidecar annotations were found in this ZIP. These are publisher partitions, not a new independently frozen project test.
4. Acquisition helpers were edited only under `work/dataset_acquisition_20261018/`. No downloaded program was executed. No new dataset was split or labelled by Codex. Subsequent training uses **only** Claude's existing reviewed SCFD/UCF manifest, under the separate explicit handover instruction.


<!-- codex-new-accident-complete-20261019 -->
## Later accident acquisition follow-up — 19 October 2026, 22:50 IST

| Dataset | Acquired videos | Clean screen candidates | Excluded / withheld | Receipt payload bytes |
|---|---:|---:|---:|---:|
| accident_benchmark_extra | 200 | 181 | 19 | 535,399,791 |
| tu_dat_public | 29 | 16 | 13 | 517,587,682 |

These are additional bounded selections, beyond the earlier real100 ACCIDENT subset. See `work/tad_review/source_research/new-accident-sources.md` for primary source links, research-use terms, camera/label limitations and skipped sources. `work/tad_review/new-accident-summary.md` lists every clean screen candidate and exclusion; `new-accident-dedup.json` retains sampled match evidence. No new anomaly labels or project split assignments. No model scoring/training.
