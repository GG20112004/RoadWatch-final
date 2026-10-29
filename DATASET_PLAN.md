# RoadWatch dataset acquisition plan

Written by Claude, 18 Oct 2026. Approved in principle by Gowri ("download whatever
is relevant; plenty of space"). Shared with Codex — whichever agent runs a step
logs it in its own worklog and in `CLAUDE_HANDOFF.md` section 11.

## Targets (from Gowri)

Per anomaly: **precision ≥90%, recall ≥90%, F1 ≥90%** (80% minimum acceptable),
with context awareness — prefer fewer false alarms. Measured on a **frozen,
source-grouped held-out road test set** per anomaly, reported with clip counts.
Stampede and mugging: no public labelled data → report as experimental unless
real labelled footage is found. Gowri has no own footage.

## Ground rules

1. Download on the laptop into `data/external/<dataset>/raw/` (new folder). Never
   overwrite existing `data/`, `artifacts/`, `storage/` files.
2. Save a receipt per dataset: URL, date, licence/terms text, file list, sizes,
   SHA-256.
3. Access-request datasets: Gowri submits the form in her own name. Agents may
   prepare the text but must not submit on her behalf without explicit OK.
4. Before any split: deduplicate across datasets (same crash/fight re-uploaded,
   trimmed, re-encoded). Group by original recording.
5. Freeze test splits **before** training. Keep validation separate.

## Exclusions from every final test set (already consumed)

Fighting027, Robbery032, Burglary039, Burglary084, the 10 road-fight-trial sources
(Fighting017/020/036/039/048, Normal_Videos572/575/580/581/582), five ACCIDENT
gallery clips, Udith rear_collision_10 + testing1/2 + ambulance WEBM, upstream fight
demo.mp4, Roboflow vehicles.mp4/vehicles-2.mp4, Pexels walking clip, OTA clips in
`traffic_rules_manifest.json`, UMN six excerpts, URFD sequences, Zenodo RSU
scenario 3 pair, NJIT stopped-vehicle demo, UA-DETRAC sources listed in handoff §5.

Model-exposure rules: **RWF-2000** (existing fight ONNX training lineage),
**SCFD and RLVS** (teammate HADS training) → allowed for training/validation of
new models, **never** in the final fight test.

## Datasets, in priority order

| # | Anomaly | Dataset | Access | Use |
|---|---|---|---|---|
| 1 | Fight | RWF-2000 | Request form from authors (Gowri submits) | Train/val only |
| 2 | Fight | Surveillance Camera Fight Dataset (SCFD), GitHub | Open | Train/val only |
| 3 | Fight | UCF-Crime Fighting/Assault/Abuse + Normal street clips via UCA timestamps (pinned HF mirror `mteb/ucf-crime` rev 8d783bb…) | Open | **Final test** (unseen videos only) + extra train |
| 4 | Fight | NTU CCTV-Fights | Request (Gowri) | **Final test** |
| 5 | Accident | CADP | Check current host/terms | Train/val/test |
| 6 | Accident | TAD (github.com/yajunbaby/TAD-benchmark) | Check host/terms | Train/val/test |
| 7 | Accident | UCF-Crime RoadAccidents (unused videos) | Open | Extra test |
| 8 | Fall | Zenodo 18375218 — more RSU scenarios beyond scenario 3 | Open, CC BY 4.0 | Road-fall test/train |
| 9 | Stopped / wrong-way | More events from Overhead Traffic Anomalies (`starwit/overhead-traffic-anomalies`) | Open | Rule evaluation |
| 10 | Crowd normals | ShanghaiTech Campus, UCSD Ped1/Ped2 | Check terms | False-alarm tests |
| 11 | Restricted zone / mugging | UCF-Crime Burglary/Robbery/Stealing unused street clips | Open | Experimental eval only |

Dropped: AI City 2019–21 (no access), TAR (overlap with UCF/Accident-Bench), WTS
(annotation access unresolved; not equivalent ground truth).

## Order of execution

1. Gowri: submit RWF-2000 and NTU CCTV-Fights access requests (waiting time).
2. Agent on laptop: download open sets 2, 3, 6, 8, 9 first; receipts + hashes.
3. Dedup + build per-anomaly manifests; freeze test splits; log digests.
4. Only then: training trials (fight first, then accident), evaluated against the
   frozen tests, existing models and new candidates side by side.
