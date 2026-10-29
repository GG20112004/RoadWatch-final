# RoadWatch dataset download status

<!-- new-accident-current:start -->
## Latest data-only request — 19 October 2026, 22:50 IST

Phase: **complete**. Extra2:249 accepted +19 quarantined,0 failed. Additional accident acquisition and camera/duplicate screening complete:

| Dataset | Acquired videos | Clean screen candidates | Excluded / withheld | Receipt payload bytes |
|---|---:|---:|---:|---:|
| accident_benchmark_extra | 200 | 181 | 19 | 535,399,791 |
| tu_dat_public | 29 | 16 | 13 | 517,587,682 |

197 clean screen candidates and32 withheld; no labels/splits/training/scoring. Full per-video reasons/lists: `work/tad_review/new-accident-summary.md`, `new-accident-disposition.csv`, `new-accident-dedup.json`. Receipts and verification.json beside each new raw set. Frozen test/plan digests unchanged. No no-hit/accuracy/ground-truth guarantee. Source terms/research: `work/tad_review/source_research/new-accident-sources.md`. Earlier dated entries below are retained history.
<!-- new-accident-current:end -->


<!-- extra2-current:start -->
## Current request: UCF extra2 + TAD timelines

Updated 19 October 2026, 22:25 IST. Phase: **complete**; 268/268 source videos screened,
249 accepted, 19 withheld, 0 errors;
7,923,871,143 payload bytes processed. Live machine-readable progress:
`data/external/ucf_crime_extra2/download-status.json`.

Selection:218 UCA street-keyword Normal candidates (including plural words,
<=650s) + all50 Abuse videos; publisher total7,923,871,143 bytes.
Same pinned revision8d783bb55269300114f9773a3c068b48a4940e4a. Existing datasets,
consumed IDs, frozen source IDs and known aliases excluded. Any conservative
aHash/pHash frozen-reference match is withheld in `screening/`; only accepted
files appear in `raw/` and the main receipt. Candidates are TRAINING ONLY after
future visual review; no labels, splits or training assigned by Codex.

TAD timelines complete and SHA256 checked:404 sheets /6464 frames /
115,689,944 bytes at `work/tad_review/timelines/`, width1280.
`EXCLUDED_SOURCES.json` marks the consumed ACCIDENT gallery duplicate;
0ThWw_efieo_00 is not a TAD filename. No raw files or existing manifests changed.
Earlier dated status sections below describe previous completed batches.
<!-- extra2-current:end -->


## Latest follow-up — 19 October 2026 (supersedes earlier scope notes below)

Acquisition is complete. No duplicate runner is active. All four additional sets
are verified: BEHAVE outdoor (115,928,183 bytes), MOT20 outdoor (140,155,911),
ACCIDENT real100 subset (239,225,591), Street Scene1783 frames (402,735,097).
Receipts: `data/external/<behave_outdoor|mot20_outdoor|accident_benchmark_subset|street_scene_subset>/receipt.json`.
Extra UCF receipt confirms71 videos; falls/OTA complete. TAD was safely extracted
and reverified; see `data/external/tad/extraction-receipt.json` and
`work/tad_review/tad-inventory.json`. CADP footage remains unavailable.
Full research table: `ADDITIONAL_DATASETS_20261019.md`.

Earlier “no training” language below describes acquisition alone. A subsequently
authorised SCFD/UCF candidate run completed before the data-only reassignment:
`20261019T064927035614Z`, selected epoch1; validation F1.8462 and frozen59-window
test F1.84 (TP21 FP6 TN30 FN2). Single test score already complete; do not repeat.
Claude Code now owns training/evaluation and application code. Codex is doing
inventory/dedup only, with no new labels/splits/training. See latest worklog note.


Updated: 2026-10-19T06:42:57.192433+00:00. Runner: **finished** (PID 15500).

Requested by Gowri on 18 October 2026; acquisition follows DATASET_PLAN.md. This report updates automatically while the background runner is active. **Do not edit this report, acquisition helpers, or active raw/partial files during downloads.** Claude can read them.

## Locations

Project root: `C:\Users\Shree Gowri\Documents\Codex\2026-10-01\hospital-surveillance-prototype-solo-project-target\outputs\road-surveillance`
New datasets: `C:\Users\Shree Gowri\Documents\Codex\2026-10-01\hospital-surveillance-prototype-solo-project-target\outputs\road-surveillance\data\external`

Each dataset has its own `raw/` folder. `receipt.json` lists completed payloads, source URLs, byte sizes and SHA-256 digests. A file ending in `.part`, or anything in `.chunks`, is unfinished and must not enter training or evaluation. Dataset-level receipts appear after the helper finishes; per-file `.download.json` receipts may appear earlier.

## Current acquisition results

| Dataset | State | Verified/completed payloads | Receipt / details |
|---|---|---|---|
| scfd | complete | 303 receipt entries / 91,552,970 bytes; 303 per-file receipts | `data/external/scfd/receipt.json` — 300 MP4 clips, 150 fight + 150 non-fight; repository Git blob hashes verified; train/val only. |
| tad | complete | 2 receipt entries / 4,543,583,554 bytes; 2 per-file receipts | `data/external/tad/receipt.json` — Full author-linked ZIP; CRC verified on completion. Safely extracted; see extraction-receipt.json. |
| ucf_crime | complete | 87 receipt entries / 1,705,045,443 bytes; 87 per-file receipts | `data/external/ucf_crime/receipt.json` — 85/85 original files present; dataset complete only after receipt and upstream SHA-256 audit. Scene/event review pending. |
| road_falls | complete | 4 receipt entries / 1,852,128,518 bytes; 4 per-file receipts | `data/external/road_falls/receipt.json` — Four RSU originals, scenarios 1/2 fall/no-fall. Scenario 3 excluded. Selected ZIP-member CRCs required. |
| ota | complete | 245 receipt entries / 5,025,304 bytes; 6 per-file receipts | `data/external/ota/receipt.json` — 4 cached event intervals; scoped completion requires receipt. Pinned source has one label-25 event, already consumed in development. No new stationary event is invented or duplicated; available new scope is two label22 plus two label23 intervals. |
| ucsd | complete | 2 receipt entries / 740,311,211 bytes; 2 per-file receipts | `data/external/ucsd/receipt.json` — Official Ped1/Ped2 archive, published MD5 required. Pedestrian-walkway controls, not stampede positives. Not extracted. |
| cadp | annotations only | 2 receipt entries / 573,337 bytes; 2 per-file receipts | `data/external/cadp/receipt.json` — Full annotations_CADP.json + author release/terms saved. Published frame-file link returns404; documented preview/20.zip not located in inspected public folders. No footage substituted. |

## Blocked or deferred sources

- **RWF-2000**: no media downloaded; Gowri must submit the authors access request in her own name. Train/validation only due to existing fight-model lineage.
- **NTU CCTV-Fights**: no media downloaded; author access request belongs to Gowri. No form submitted by Codex.
- **CADP footage**: annotations acquired, frame link404 and preview path unresolved. Public Drive metadata probes are in `work/dataset_acquisition_20261018/cadp-*`. Do not mistake stage-1 dummy boxes for crash/object boxes.
- **ShanghaiTech Campus**: deferred; author page and OneDrive link found, footage/terms availability not yet verified. UCSD acquisition is the current optional crowd-control download.
- AI City, TAR and WTS were not downloaded in this batch, as directed by the plan. No random replacement mirrors or gated access bypasses used.

## What Claude should do next

1. Read DATASET_PLAN.md and this live report. Check `work/dataset_acquisition_20261018/batch-status.json`; do not start a duplicate downloader while phase is running.
2. Use only complete files whose hashes match their receipts. UCF expected upstream LFS SHA-256 and sizes are in `data/external/ucf_crime/pinned-source-file-metadata.json`; the final runner audit is `work/dataset_acquisition_20261018/ucf-lfs-verification.json`.
3. Inspect retained source README/licence/terms. SCFD repository MIT text does not establish underlying YouTube-video rights; TAD standalone licence not verified. Preserve citations/restrictions. UCA provenance JSON retains publisher annotation digests and pinned source revision.
4. Safely extract archives into new derived folders after checking member paths/sizes; never execute downloaded scripts. UCF clips are unreviewed scene candidates; inspect actual street scenes and event intervals. Full original recordings are retained, not just retrieved windows.
5. Deduplicate original events across datasets and all earlier project sources before assigning source-group train/val/test roles. RWF/SCFD/RLVS stay out of final fight tests. Previously consumed source exclusions remain in DATASET_PLAN.md. All new split roles remain unassigned.
6. Freeze test manifests before training. No accuracy claim follows from downloading these files. Mugging and stampede remain experimental; no verified positive stampede ground truth acquired.

## Scope and operation

- No training, fine-tuning, model inference, threshold changes, live-model replacement or application-source changes performed by this acquisition.
- No dashboard/camera or regression tests run. Existing datasets, models, evaluation manifests and predictions were preserved. New helper code is isolated to `work/dataset_acquisition_20261018/`.
- Transfers use resumable exact HTTP byte ranges and reject ignored ranges. No unbounded whole-shard fallback for Zenodo/OTA. Stalled transfers retry with bounded attempts. Some hosts are slow; completion time is unknown.
- 19 October fix: 60-second network timeouts, 300-second range deadlines and eight attempts with capped exponential backoff. Existing prefixes and hashed chunks are reused. Exclusive runner/helper file locks prevent duplicate writers.
- Keep-awake request: released (runner stopped). Windows denied the powercfg setting change; this runner instead requests system wakefulness for its lifetime. Keep the laptop plugged in; do not manually put it to sleep.
- Dataset completion rechecks saved SHA-256 digests, requires existing CRC/MD5 rules, and appends a dated note to CLAUDE_HANDOFF.md section11. No TAD/UCSD archive extraction, splits or new labelling by this runner. Claude-owned training directories are untouched.
- Background runner owns only the new download files and this status report. Progress/error logs: `work/dataset_acquisition_20261018/{tad,ucf,falls,ota,ucsd}.log`. After it finishes, failed tasks can be resumed individually using their `.py` helper with the existing shared Python interpreter; do not run two copies of the same helper.
- Interpreter: `C:\Users\Shree Gowri\Documents\Codex\2026-09-29\files-pasted-by-the-user-i\outputs\hospital-surveillance\.venv\Scripts\python.exe`. No packages were installed or upgraded.

## Data-only verification completed — 19 October 2026

TAD extraction reverified; `work/tad_review/tad-inventory.json` inventories404 MP4s with duration/fps and qualified camera observations. No start/end accident-frame annotations in archive. `work/tad_review/dedup-report.json` covers608 videos plus3065 sampled stills. One exact excluded-gallery duplicate found (`ACCIDENT/0ThWw_efieo_00.mp4`);52 unconfirmed perceptual pairs require review. CADP pixels unavailable. No new labels/splits/training under this follow-up. See latest worklog and research table.


### 19 October 2026 — Codex: extra2 acquisition and TAD timeline task started

Data-only. Planning found207 remaining UCA street-keyword normal candidates (<=650s) and all50 Abuse videos after existing/consumed/frozen source-ID and known-alias exclusions. Same pinned mteb revision8d783bb55269300114f9773a3c068b48a4940e4a. Publisher source total7,803,401,416 bytes. Abuse042 exceeds650s and is retained because the request says all Abuse;650s restriction applied to normals. New folder data/external/ucf_crime_extra2/ only.75 frozen clip/original references hashed and sampled read-only; any aHash<=8 AND pHash<=12 hit is withheld in screening/, not accepted raw/. Candidate captions/categories are retrieval metadata, not labels. Live progress: extra2/download-status.json; receipt.json lists accepted payloads only, quarantined-receipt.json lists withheld originals. No labels/splits/training or Claude-owned edits. TAD16-frame timestamped sheets are being generated under work/tad_review/timelines/ (max width1280). Confirmed ACCIDENT gallery duplicate0ThWw_efieo_00 marked EXCLUDED in EXCLUDED_SOURCES.json; it is not a TAD filename. Keep laptop plugged in; runner requests temporary system wakefulness. Completion will be logged separately.


### 19 October 2026, 22:29 IST — Codex: extra2 recovery complete; additional accident acquisition started

Read CODEX_WORKLOG.md and latest CLAUDE_WORKLOG.md first. Claude owns all application/model/training/test paths, including work/tad_accident/. Codex did not edit or run those. Extra2 resumed ONLY40 failed/missing IDs;228 completed accepted/quarantined rows were carried forward without modifying their payload/sidecar files. Final phase complete:268 videos,7,923,871,143 bytes; accepted249 (200Normal,49Abuse), quarantined19 (18Normal,1Abuse). Independent upstream LFS SHA256/size and frozen-source checks passed; final receipts+verification.json written. No frozen manifest changes.

Accident task: rechecked primary ACCIDENT publisher/Kaggle terms (CC BY-NC-SA4.0), TADS author README (Baidu only, standalone terms not verified), NJIT AccidentDetection README (public Drive, no explicit footage licence verified), TU-DAT author repository and publication (public Drive, noncommercial research permitted with citation). Downloading200 additional source-distinct REAL ACCIDENT files (40/type, <=16MiB each), excluding all100 previously acquired source IDs, into data/external/accident_benchmark_extra/. Selected ZIP members only, no full17GB ZIP and no synthetic clips. Archive member CRC+SHA receipts required. TU-DAT public thumbnail camera screening is under data/external/tu_dat_public/; no event labels assigned. No TADS/NJIT video download while permission/usable-camera scope remains unverified. New-accident dedup report will cover every TAD video, frozen road-accident-test187 windows, prior consumed references and still sequences. No labels/splits/training/scoring.


<!-- codex-review-material-complete-20261020 -->
### 20 October 2026 (client date) — Codex: decode checks and48-frame review material complete

All originals preserved. No anomaly labels, project groups/splits, model training or scoring. Protected application/training/evaluation paths were not changed.

- Targeted full decode: 15/15 usable decoded sequences; 0 unusable. Nine container frame-count mismatches; native header-end seeking failed for all15. Use sequential frame PTS/count; decoder diagnostics retained. This proves review usability of returned content, not completeness of the original event/source tail.
- Accident sheets: 212 =197 prior candidates +15 decode-usable additions;48 timestamped frames each. Previous separate quality/overlap cautions remain; `new-accident-clean.txt` and prior screening decisions were NOT rewritten.
- Accepted extra2: 249 sheets;48 timestamped frames each; all2140 original timed UCA caption segments retained verbatim. No quarantined videos included. Captions are unverified publisher annotations, not assigned project labels.
- Background hints:229 videos;44 similarity pairs;10 multi-video hint components and181 singletons. These are unverified camera/background hints, NOT source-group or split assignments.

Outputs: work/tad_review/REVIEW_MATERIAL_SUMMARY.md; new-accident-decode-check.json; new_accident_timelines/index.json (+index.md/per-video.md); extra2_timelines/index.json (+index.md/per-video.md with all2140 timed UCA captions); new-accident-groups.json. Detailed verification: review-material-verification.json. Warning records:9 (repeated sample indices and/or unchanged publisher timing discrepancies; see JSON). Previous197-clean/32-withheld screening report/list unchanged. No protected files opened by these helpers. Sources stayed under data/external; outputs under work/tad_review and append-only documentation. No downloaded executable installed/run, no network acquisition. Keep-awake held during helpers then released. Machine-observed UTC artifact timestamps retained; human-facing completion date follows the supplied20 October client date.


### 20 October 2026 — Codex data-only street pedestrian review and appendix complete

- Confirmed/refined new-accident camera hints:229 videos,1 higher-priority pair/component,43 weak leads retained,227 singletons. Updated old review summary/verification metadata to supersede initial44-pair broad pass. Hints only; no project groups assigned.
- Downloaded10 author-hosted raw MOT17/MOT20/TUD MP4s,208,748,470 bytes,three new collections under data/external/mot17_street_pedestrians, mot20_street_pedestrians and mot15_tud_pedestrians. CC BY-NC-SA3.0 terms and attribution retained; original-source conditions still apply. Per-source original/accepted/withheld receipts include SHA256.
- Cross-screened against1,367 reference video paths,all404 TAD originals,187 accident-test windows,59 fight-test windows,268 extra2,229 new-accident videos,consumed video sources and1,282 consumed DETRAC/OTA stills. Fresh source SHA checks and cached/recomputed aHash+pHash; thresholds a<=8,p<=12, low-texture omitted. No hit is not proof of independence. Both frozen manifest digests unchanged.
- Four similarity-withheld videos: MOT17-03/04 and MOT20-06/08 (matching pairs). Also withheld MOT17-09 for uncertain sheltered-arcade outdoor suitability. Originals preserved; withheld entries excluded from accepted index.
- Five accepted UNLABELLED review candidates: MOT17-08,MOT20-04,TUD-Campus,TUD-Stadtmitte,TUD-Crossing. Five1280-wide48-frame sheets,240timestamped tiles,index.json/index.md in work/tad_review/street_negatives_timelines/. RawSHA and sheetSHA/dimensions/sample counts verified. Sparse visual review does not certify incident absence. Lying-on-road negative remains unverified/missing. No labels/splits/model inference/training/scoring; no protected files edited. Keep-awake held during acquisition/screening/final verification and released afterward.
- DATA_APPENDIX.md written under work/tad_review: actual logged training roles versus downloads/plans, counts by units, provenance/licence unknowns and dedup limits; concurrent Claude street retraining recorded as started, not claimed completed. Evidence snapshot data-appendix-evidence.json. Reports street-negatives-dedup.json,street-negative-scene-review.json,street-negative-final-verification.json.


### 20 October2026 — Codex add-on A/B/C complete (data only)

Downloaded500 videos:143 remaining pinned UCF Robbery MP4s (2,868,006,998 bytes),zero remaining Abuse;357 SCVD v3 base converted Violence/Normal AVIs (270,034,958 bytes). SCVD publisher CC BY-NC-SA4.0 metadata retained; original rights conditions apply. UCF original/source usage terms remain; mirror is not independent footage licence. No RWF/SCFD/RLVS test use.

Dedup: 2114 reference videos,404 TAD originals,1282 consumed stills; includes old extra/extra2,new accidents,SCFD and four current frozen test/context manifests. SHA plus aHash<=8 AND pHash<=12;48..512 target frames with crop variants; any hit withheld, including weak/new-new backgrounds. No-hit is not proof of independence.

| Dataset | Downloaded | No-hit unlabelled review | Withheld |
|---|---:|---:|---:|
| ucf_crime_extra3 | 143 | 93 | 50 |
| scvd_public_v3 | 357 | 87 | 270 |

All500 sources have48 timestamped review tiles (24,000 total),1280px sheets;accepted-only index work/tad_review/extra3_timelines/index.json;withheld separate quarantined-index.json;all-index.json includes every source and cautions. 1083 UCA caption segments with original times/text verified verbatim. SHA256 of every original,sheet,background freshly rechecked. UCF143 pinned LFS SHA verified;SCVD357 selected ZIP CRC/size verified. Frozen manifests unchanged. Zero sheet errors.

No incident labels/splits/model training/scoring,source repairs or app changes; protected folders unchanged by Codex. Scene/camera suitability and event timing remain for Claude review; SCVD can include indoor scenes, Robbery does not mean fight. Originals remain under screening with explicit accepted/quarantined receipts, never automatically approved training data. Keep-awake held through helper completion/released afterward. Research/licence/skip table:work/tad_review/source_research/ADDON_FIGHT_SOURCES_20261020.md. Reports:extra3-dedup-report.json,extra3-summary.json,extra3-final-verification.json.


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

### 21 October 2026 — Weapon data research/acquisition/audit complete (data only)

| Collection | Images | Videos | No-hit structurally valid review candidates | Withheld |
|---|---:|---:|---:|---:|
| weapon_dangerous_items | 4000 | 0 | 0 | 4000 |
| weapon_scvd_replay | 0 | 3 | 3 | 0 |
| weapon_simuletic | 141 | 0 | 139 | 2 |
| weapon_us_mock_attack | 5149 | 0 | 5134 | 15 |
| weapon_yolo26n_research | 0 | 0 | 0 | 0 |

Reference coverage: **13496 fresh-SHA media paths; 242814 perceptual descriptors; 0 decode gaps**. Frozen manifest hashes unchanged. Cross-new-source possible matches: 0; exact duplicate groups inside new holdings: 167. Internal repeats are audit hints, not independent recordings or new project groups.

Dangerous Items **all 4,000 images withheld for unresolved underlying rights** after the visual sample showed stock watermarks and product close-ups. Its publisher CC BY metadata does not establish ownership of every constituent image. The original archive remains for provenance; do not train or redistribute it without resolving this.

The inert checkpoint was compared by SHA with 29 existing weight files: 0 exact matches. This does not identify training exposure; none of the weights were deserialised or scored.

Original annotation structure (full dataset):
- weapon_dangerous_items: 4000/4000 image/annotation pairs; 4379 boxes; 0 empty files; 0 structural issue records; publisher classes/IDs {'Machete': 879, 'Knife': 880, 'Baseball Bat': 872, 'Rifle': 875, 'Gun': 873}. See annotation-audit.json for affected files. Original labels retained unchanged; no semantic accuracy certified.
- weapon_simuletic: 141/141 image/annotation pairs; 269 boxes; 0 empty files; 0 structural issue records; publisher classes/IDs {'0': 139, '1': 130}. See annotation-audit.json for affected files. Original labels retained unchanged; no semantic accuracy certified.
- weapon_us_mock_attack: 5149/5149 image/annotation pairs; 2721 boxes; 3615 empty files; 0 structural issue records; publisher classes/IDs {'Handgun': 1714, 'Short_rifle': 797, 'Knife': 210}. See annotation-audit.json for affected files. Original labels retained unchanged; no semantic accuracy certified.

Downloaded **9,290 images, three short original AVI examples and one inert detector checkpoint**. Final per-file SHA receipts, extracted-member inventories, pinned metadata and full audit are in the source folders and `weapon_metadata/`. The video examples have 48-frame timestamped sheets in `weapon_metadata/replay_sheets_verified/`. No operational feature was installed.

Research: work/tad_review/source_research/WEAPON_SOURCES_20261021.md. No Claude-owned edits; no project labels/splits/training/scoring; no models loaded. Original source receipts preserved and final accepted/withheld/quarantined receipts written. Temporary own keep-awake released; final process audit follows.
