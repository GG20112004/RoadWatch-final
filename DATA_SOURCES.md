# Data sources and licences

> **No dataset footage, frames, archives or labels are included in this repository.** Everything below stays on the development machine under `data/` (excluded by `.gitignore`). Each dataset keeps its publisher's licence and terms; this repository grants no additional rights. Several sources are **non-commercial** (CC BY-NC-SA, research-only permissions) or have **unresolved footage rights** — check before any reuse.
>
> Copied from Codex's data appendix (`work/tad_review/DATA_APPENDIX.md`, snapshot 20–21 October 2026) on 22 October 2026, unchanged except for this note and the "Updates after the snapshot" section at the end.

---


Snapshot: 20 October 2026 (client date). Compiled from CODEX_WORKLOG.md, CLAUDE_WORKLOG.md, CLAUDE_HANDOFF.md, DATASET_PLAN.md and acquisition/review receipts. This is an inventory of recorded use, not a claim that every downloaded dataset was trained on. Unknown means the available evidence does not establish the fact. Claude's concurrent training may advance after this snapshot.

Counts of source videos, derived windows, frames and archives are different units. Publisher train/test folder names do not establish project split membership. Multiple clips may share one recording, camera or event; do not sum these rows as independent examples. Licence descriptions reflect retained publisher terms, not a grant of additional rights. A repository's code licence does not automatically license its footage.

## Locally trained or evaluated data

| Dataset / source | Licence / terms established | Local counts and actual recorded use | Dedup / exclusion status |
|---|---|---|---|
| [SCFD](https://github.com/seymanurakti/fight-detection-surv-dataset) | Repository MIT text retained; underlying heterogeneous source-video rights not independently established | 300 downloaded MP4s (150 fight,150 non-fight). Used for fight train/validation with reviewed UCF. Combined completed run:519 train windows;113 validation windows/40 groups. SCFD-specific counts within that run unknown here. | Training-exposed; excluded from final fight test. |
| [UCF-Crime mirror](https://huggingface.co/datasets/mteb/ucf-crime), [UCA captions](https://github.com/Xuange923/Surveillance-Video-Understanding) | Original footage usage rights unresolved; public mirror/code licence is insufficient evidence | Pinned revision8d783bb55269300114f9773a3c068b48a4940e4a. Initial85 videos + extra71 + extra2 batch268 (249 accepted,19 quarantined). Reviewed UCF fight windows:286 train (115 fight/171 non-fight),50 val (27/23); frozen59 test (23/36),14 original recordings. Earlier10-source/23-window development trial is consumed, not a fresh test. | Original-group exclusions plus SHA/aHash/pHash screens; extra2 quarantines withheld. Fighting027,Robbery032 and consumed trial recordings stay outside fresh final tests. 424 source files across acquisitions are not necessarily424 independent recordings. |
| [TADBench](https://github.com/UnicomAI/UnicomBenchmark/tree/main/TADBench) | No standalone dataset licence verified; author README retained | 404 original MP4s extracted. Publisher372 train/32 test files. Project1,363 windows:929 train (484 accident/445 normal),247 val (160/87),187 frozen test (56/131). Frozen test39 original groups/44 videos. Two-second and four-second contexts share membership; not independent sets. Claude has trained local accident candidates. | Source/camera grouping and consumed-source exclusions logged. Frozen manifest SHA73bdda2ccf0603668001d8c7a443de1b0652b123bd804ffaee6c833e41891928. Original archive has category/folder annotations; no accident start/end frame annotations established. |
| [UA-DETRAC Kaggle mirror](https://www.kaggle.com/datasets/bratjay/ua-detrac-orig/data) | Mirror footage licence unknown in verified records | Vehicle detection/tracking, not incident labels. Pilot160 frames (80/80 train/val). Expanded1,280 (880 train/400 val),16 original publisher-train recordings (11/5). Holdout627 unique prepared frames/8 publisher-test recordings;320 detection and320 tracking observations overlap frames. Used for local detector development/training/evaluation. | Consumed holdout recordings cannot become fresh tests after model choices. Original recording grouping retained; local vehicle class merges car/bus/van/other. |

Latest Claude worklog also records construction of street-augmented training manifests: accident train538 positive/1,125 negative, val183/171; fight train229/765, val59/109. It reports119 new recording groups (18 validation), three videos dropped for frozen-fight links, and training started. These are concurrent Claude-owned assignments, not labels made in this task. Completion/results of those runs are unknown at this snapshot. Newly acquired MOT footage below has not been assigned to those manifests by Codex.

## Additional acquired data and review material

| Dataset / source | Licence / terms established | Inventory and recorded role | Dedup / exclusion status |
|---|---|---|---|
| [ACCIDENT benchmark](https://accidentbench.github.io/index.html), [Kaggle](https://www.kaggle.com/datasets/picekl/accident) | Publisher metadata CC BY-NC-SA4.0 | 100 subset +200 extra MP4s downloaded. Five older gallery clips were consumed development examples.187 extra-video timeline sheets available; not all are automatically cleared for training. Claude's latest street build uses reviewed new footage; dataset-specific assigned counts unknown here. | Cross-checks against TAD,frozen tests,consumed sources. Exact duplicate0ThWw_efieo_00 excluded. Decode usability does not remove other overlap/scene cautions. |
| [TU-DAT](https://github.com/pavana27/TU-DAT) | Custom noncommercial research permission; cite authors; no for-profit/repackaging. Article licence is separate. | 29 MOVs;25 review sheets after decode checks. Original annotations include detector-derived boxes, not independently verified manual incident truth. Claude reviewing new footage; per-dataset project split counts unknown here. | Same cross-dataset screens. Full-decode additions retain prior non-decode cautions. |
| [BEHAVE](https://groups.inf.ed.ac.uk/vision/DATASETS/BEHAVEDATA/INTERACTIONS/) | Custom research permission with citation | Eight AVI segments from one original Clip1 recording; seven VIPER XML files plus markup/terms. Acquired/inventoried/screened; no local model-training role established. | All eight must be treated as related recording material; sparse cross-dataset screen, not proof of independence. |
| [MOT20 outdoor subset](https://motchallenge.net/data/MOT20/) (`mot20_outdoor`) | CC BY-NC-SA3.0; author terms retained | Two raw videos MOT20-03/05 plus label ZIP/terms. Crowd tracking/control review; no stampede truth or local training established. | Inventory and duplicate screening logged; not a stampede/crush test. |
| [Street Scene subset](https://zenodo.org/records/10870472) | CC BY-SA4.0 | 1,783 JPEGs (publisher Test016451,Test0351,132,Train043200) and35 ground-truth files. One fixed camera; acquired/reviewed. Publisher names are not project split assignments. | Consumed frames screened; tracking identifiers do not establish anomaly labels. No local training use established. |
| [RSU multi-perspective falls](https://zenodo.org/records/18375218) | CC BY4.0 | Four newly downloaded MOVs from paired scenarios1/2; scenario3 pair already consumed: six views,three scenario families in total. Staged outdoor-fall development/review; no local ML training established. | Paired cameras/scenario clips are related; old scenario3 consumed. |
| [Overhead Traffic Anomalies](https://github.com/starwit/overhead-traffic-anomalies) | CC BY-NC-SA4.0 | New four intervals:239 JPEGs+six metadata files, categories22/23. Earlier wrong-way/stopped-vehicle development sources consumed. No new category25 interval downloaded. Traffic-rule development/review, not local incident-model training established. | Pinned revisiona850526f75efb820361b552c1409c3dd0c78a75c; consumed event overlap exclusions retained. |
| [UCSD anomaly](http://svcl.ucsd.edu/projects/anomaly/dataset.htm) | Standalone licence not verified on fetched author page; archive README terms not inspected | Two archives,740,311,211 bytes. Extraction/use counts unknown; no local training use established. | No claim of completed video-level dedup or approved split. |
| [CADP](https://ankitshah009.github.io/accident_forecasting_traffic_camera.html) | Research/noncommercial,citation; other use requires author permission | Annotations and author release only; zero footage downloaded because footage link returned404. No local CADP-video training. | Annotation/source-ID checks possible; unavailable pixels cannot undergo perceptual comparison. |
| [MOT17 pedestrian candidates](https://motchallenge.net/data/MOT17/) (`mot17_street_pedestrians`) | CC BY-NC-SA3.0, attribution/noncommercial/sharealike; retain original-source conditions | Four raw MP4s downloaded. One accepted for unlabelled review (08); two similarity-withheld (03/04);09 withheld for sheltered-arcade uncertainty. Zero assigned train/val/test. | SHA and dual aHash/pHash against required corpus. No-hit does not prove independence. |
| [MOT20 pedestrian candidates](https://motchallenge.net/data/MOT20/) (`mot20_street_pedestrians`) | CC BY-NC-SA3.0, same conditions | Three raw MP4s;04 accepted for unlabelled review;06/08 similarity-withheld. Zero assigned train/val/test. | Both members of matching pair withheld; earlier MOT20 subset included in reference inventory. |
| [MOT15 TUD pedestrian candidates](https://motchallenge.net/data/MOT15/) (`mot15_tud_pedestrians`) | CC BY-NC-SA3.0 plus retained original-source conditions | Three raw MP4s:Campus,Stadtmitte,Crossing; all accepted for unlabelled review. Very short clips (Campus2.84s). Zero assigned train/val/test. | No sparse dual-hash hits found; review candidates only, no negative ground truth. |

New pedestrian audit:10 source videos,208,748,470 bytes video payload (208.75 MB decimal); five accepted review sheets/240 timestamped tiles, five withheld (four hash similarities,one scene uncertainty). Reference coverage1,367 video paths,including404 TAD originals,187 accident-test windows,59 fight-test windows,268 extra2 and229 new-accident videos,plus consumed references and1,282 consumed DETRAC/OTA stills. Same-camera hints for229 new accident videos:one priority pair/component,43 weaker leads; hints are not definitive groups or split assignments.

## Legacy development, inherited exposure and non-acquired sources

| Source | Terms / count | Recorded role and limits |
|---|---|---|
| [NgMQuang pretrained fight repository](https://github.com/NgMQuang/Lightweight-YOLO-based-real-time-violence-detection-on-CPU) | Code licence does not license underlying videos; inherited exact training inventory unknown | Upstream RWF-derived training described; Hockey/Movies/RLVS reported for cross-dataset evaluation. Local pretrained inference/development. Do not assume those evaluation datasets were training data without checkpoint-specific evidence. |
| [Intelligent-HADS](https://github.com/Shreyas1105/Intelligent-HADS) | Underlying dataset rights/counts/splits unknown | README reports RLVS,SCFD and unnamed public falls training. Teammate's80% is not independently reproduced. Treat reported exposed sources conservatively; no raw RLVS/RWF local acquisition verified. |
| [Udith accident model](https://github.com/Udith-creates/Intellignet-Traffic-Incident-Detection) | Custom training data provenance/licence/split/count unknown | Pretrained accident inference and author sample development:rear_collision_10,testing1,testing2,ambulance assets. CADP/TAD/ACCIDENT training overlap unknown. |
| URFD | Underlying terms unknown here | Ten named consumed derived review videos:four falls,six ADL. Indoor development diagnostics, not road performance evidence. Full raw inventory unknown. |
| UMN | Underlying terms unknown here | Six normal/escape excerpts from one compilation, lawn/hall/plaza. Crowd-rule development; not independently labelled stampede/crush evidence. |
| Pexels walking clip | Pexels terms apply; retained licence evidence unknown | One approximately17-second walking source reused for pose/demo/development control. Aliases are not independent examples. |
| Roboflow Supervision vehicles/vehicles-2 | Footage licence unknown; code MIT is insufficient | Two normal traffic development controls, not fresh final tests. |
| NJIT stopped-vehicle author demo | Underlying footage permission unknown | One processed/overlay source reused via excerpts; stopped appearance is not confirmed mechanical failure. Development only; new acquisition rejected for uncertain rights. |
| [Ultralytics bus image](https://ultralytics.com/images/bus.jpg) | Image licence unknown here | One pose smoke-test still. No incident accuracy evaluation. |
| Generated numeric pose sequence | Internal synthetic data; external licence not applicable | Skeleton-rendering demonstration, no detection accuracy claim; frame/example count unknown here. |
| AI City / WTS proposed source | Access/source edition unresolved; permissions pending | Inventory/planning only; no selected payload videos downloaded or training established. Do not report a planned split as completed training. |
| RWF-2000 / NTU CCTV-Fights official downloads | Author access/release conditions apply; user request/approval unresolved | No successful local official payload acquisition verified. Earlier model exposure is separate from locally downloaded data. |

## Evidence and limitations

- Acquisition: each `data/external/<dataset>/receipt.json`; new pedestrian sources also have accepted-receipt.json and withheld-receipt.json with original SHA256 and terms references. Source originals were not repaired/re-encoded.
- Review: `street_negatives_timelines/index.json`, `street-negative-scene-review.json`, `street-negative-final-verification.json`, `street-negatives-dedup.json`, `new-accident-decode-check.json`, `new-accident-groups.json`, `new_accident_timelines/index.json`, `extra2_timelines/index.json` in this directory.
- Frozen fight manifest SHA836286c5e9fcd36b45e9f37d9cdb9961e62d01f024348868a0c9b4b95c042a48; accident SHA above. Both unchanged during this task; opened read-only only for requested overlap checks.
- New pedestrian dual-hash screen:64-bit aHash distance<=8 and pHash<=12, low-texture samples omitted; limited temporal/crop sampling. Conservative matches withheld. Neither no-hit nor decoded usability certifies clean independence, complete source content or absence of incidents.
- No project labels/splits, model training or scoring were performed by Codex in this task. Forty-eight sampled images cannot certify an entire clip as accident/fight-free. A verified lying-on-road negative remains missing. New footage is for subsequent human review, not immediate final-test expansion.
- Source-rights unknowns are documented rather than silently replaced with a mirror/code licence. Dataset-specific roles within Claude's concurrent street retraining remain unknown until its final worklog records them.


## Add-on acquisition — 20 October2026

Data-only later acquisition; no new project split or training use assigned by Codex. Source-rights caveats and methodological limits above still apply.

| Dataset | Source / terms | Videos | No-hit review | Withheld | Actual new role |
|---|---|---:|---:|---:|---|
| ucf_crime_extra3 | Pinned mteb/UCF-Crime; original footage terms unresolved, no blanket mirror licence | 143 | 93 | 50 | Unlabelled acquisition/review only; no project train/val/test assignment |
| scvd_public_v3 | Publisher Kaggle SCVD v3; CC BY-NC-SA4.0, original-source rights retained | 357 | 87 | 270 | Unlabelled acquisition/review only; no project train/val/test assignment |

Five hundred48-frame sheets;24,000 tiles. Any SHA/dual-hash hit withheld conservatively, including camera/background similarity. See extra3-dedup-report.json and extra3-final-verification.json. New SCVD is distinct from already-used SCFD. No independent street-only/fight-positive claim; publisher categories and partitions are unverified provenance.


## Final acquisition wrap-up — 21 October 2026

| Collection | Downloaded | Accepted for unlabelled review | Withheld | Licence / rights |
|---|---:|---:|---:|---|
| ucf_crime_extra3 | 143 | 93 | 50 | Original UCF/source conditions; blanket footage licence unverified |
| scvd_public_v3 | 357 | 87 | 270 | Publisher CC BY-NC-SA4.0; original-source rights retained |
| uhd_static_traffic | 3 | 3 | 0 | CC BY4.0; retain original author attribution/terms |
| lisbon_traffic_controls | 8 | 5 | 3 | CC BY4.0; retain original author attribution/terms |
| thika_highway_controls | 2 | 0 | 2 | CC BY4.0; retain original author attribution/terms |
| meva_outdoor_rest | 2 | 0 | 2 | CC BY4.0; retain original author attribution/terms |
| mot15_waiting_controls | 1 | 1 | 0 | CC BY-NC-SA3.0, retain original-source conditions |

Extra3+SCVD:500 downloaded,180 review candidates,320 withheld;50048-frame sheets and1,083 original timed UCA captions. Negatives2:16 downloaded (2,720,631,787 bytes),9 review candidates,7 withheld;1448-frame sheets/672 tiles;two MEVA sources lack reliable sampled timestamps. Four sources have decoder/timestamp concerns (Thika B/G and two MEVA); concerns overlap perceptual exclusions, so do not sum reasons as independent files. Original16 SHA256 verified;13 publisher MD5 values rechecked; all acquisition receipts complete. No further download started during wrap-up.

Negatives2 dedup:2,614 reference video paths,404 TAD originals,1,282 consumed stills,including all four frozen test/context manifests,old extra/extra2/extra3,SCVD,MOT/TUD and new accident footage. SHA plus dual64-bit aHash<=8 AND pHash<=12. Every hit withheld; sparse no-hit is not proof of independence or incident absence. No reference coverage missing/changed; frozen manifest hashes unchanged. Two MEVA timestamp failures cannot receive perceptual clearance; SHA checked and they remain withheld. Thika source bytes match publisher hashes but seeking produced decoder warnings; source defect versus decoder limitation unknown. No repair/re-encode attempted.

Not established/found:verified usable person lying/crouching on a road/pavement;verified usable sitting footage with reliable sampled timestamps;continuous rain-video coverage;cleared highway hard negatives (the two downloaded highway sources are withheld). Night-timestamp traffic footage was acquired,but no full-clip accident/fight-absence label is asserted. Camera stability,ordinary activity and event absence still require human review. AAU RainSnow public archive contained sparse image samples,not video;HVSD retrieval403 and original UCSD highway endpoint unavailable.

Accepted/withheld/quarantined receipts are beside each new dataset; originals and earlier acquisition receipts preserved. Final outputs:work/tad_review/negatives2_timelines/index.json,index.md,quarantined-index.json,all-index.json;negatives2-dedup-report.json;negatives2-summary.json;negatives2-final-verification.json;source_research/NEGATIVES2_SOURCES.md. No new incident labels,project splits,training,scoring or Claude-owned file edits. Bounded media workers joined;temporary keep-awake released in finally; final process audit recorded separately.

### 21 October 2026 — Codex weapon data-only add-on complete (section 11 dated note)

Research report: work/tad_review/source_research/WEAPON_SOURCES_20261021.md. Downloaded 5,149 Seville staged-CCTV JPG/XML pairs (5,134 no-hit review / 15 withheld), 141 synthetic Simuletic PNG/YOLO pairs (139 / 2), three SCVD short original AVI candidates (3 / 0), and one inert academic YOLO26n checkpoint. Dangerous Items 4,000 JPG/XML pairs downloaded/integrity verified but ALL WITHHELD: sample shows stock watermarks/product imagery, so underlying rights unresolved despite publisher CC BY metadata. Full structural audits: zero box-format issue records; semantic correctness unknown. Duplicate checks: 13,496 fresh-SHA references / 242,814 descriptors, no decode gaps, frozen manifests unchanged; 167 internal exact duplicate groups retained as hints, not independent recordings. Checkpoint SHA differs from 29 held weights; no checkpoint loaded. Receipts, original annotations and ZIP inventories retained. No project labels/splits/training/scoring; no Claude-owned files changed. Final own-helper process audit found none running; Claude dashboard left untouched.

---

## Updates after the snapshot (22 October 2026)

Facts recorded in `CLAUDE_WORKLOG.md` and `DEMO_VIDEOS/RULES_DEMOS.json` after the appendix above was written. Same licence caveats apply.

- **Experimental possible-weapon detector** (`artifacts/models/weapon/20261021T143734Z`): trained and validated only on the Seville staged university CCTV pairs listed above (3 cameras; validation on one held-out camera). Dangerous Items stayed withheld and was not used. The three SCVD example videos were only viewed qualitatively, not scored. No frozen test.
- **Accident and fight video candidates** (street-augmented manifests in `data/training/`): the accident v3 manifest references TAD, ACCIDENT benchmark extra, TU-DAT and UCF-Crime extra2 (street negatives); the fight v2 manifest references SCFD, UCF-Crime (initial, extra, extra2, extra3), SCVD v3, ACCIDENT benchmark extra and TU-DAT. Counts per dataset are in those manifests. Frozen tests: TAD traffic-camera (187 windows), street accident (134 windows), UCF-Crime street fight (59 windows). How often each was scored is in the README.
- **Demo pack** (`DEMO_VIDEOS/`, clips not in this repository): byte-identical copies of street-library development clips. Codex refreshed the crowd pair on 22 October to MOT20-04 (incident) and MOT17-04 (normal), both CC BY-NC-SA 3.0. Demo clips are development examples, not test data.
