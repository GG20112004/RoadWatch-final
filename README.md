# RoadWatch

A local prototype that watches road and street video for anomalies — accidents, fights, falls, wrong-way or stopped vehicles, crowd surges and restricted-zone entry — and raises alarms for a person to review. It runs on one Windows PC with an NVIDIA GPU, through a Streamlit dashboard.

**Status: research prototype.** No detector reaches the project target (precision, recall and F1 all ≥ 90%). Alarms are candidates for human review. Emergency services are not connected; the police/ambulance pages are simulations.

## What it does

- **Live monitor** — webcams, RTSP/HTTP streams, or an **uploaded video played as a live camera**. Each source runs the live detectors: a third-party accident YOLO model, a third-party fight detector (ONNX), people/vehicle tracking and pose, and rule checks (restricted zone, fall, stopped vehicle, wrong-way, crowd risk). Alarms show a big red **ANOMALY DETECTED** banner next to the view, play a siren until silenced, and appear as red markers on a 30-second score chart.
- **Alerts** — each candidate is saved with privacy-preserving evidence (boxes on a blank canvas, never source pixels) for review and acknowledgement.
- **Demo mode** — plays prepared clips with their saved, hash-verified detections replayed in sync with the video (no detector runs).
- **Details** — model results with counts and test reuse, data provenance, evaluation pages, guided checks, and an optional local blockchain ledger demo.
- **Offline work** — training and evaluation scripts for video models (R(2+1)D-18) and the experimental possible-weapon detector, with frozen test sets that are kept separate from training and model selection.

## Repository layout

| Path | Contents |
|---|---|
| `dashboard/` | Streamlit app (`app.py` → `command_center.py`) and panels |
| `edge/` | Camera workers, live models, replay/check runners, training and evaluation code, Codex's demo rules (`rules_*.py`) |
| `shared/` | Alert policy, scene/traffic rules, incident store, model status, demo catalogue |
| `tests/` | Python `unittest` suite and Node checks for the browser alarm and demo player |
| `scripts/` | PowerShell helpers (`run_dashboard.ps1`, demo and check scripts) |
| `docs/` | Guides and dated reports; `project-history.md` is the earlier change log |
| `DEMO_VIDEOS/` | Demo pack manifests and README (the clips themselves are not in the repo) |
| `artifacts/MODELS.md` | Names and SHA-256 of every model weight file (weights are not in the repo) |
| `blockchain/` | Optional local Hardhat ledger demo |
| `work/` | Research scripts, reports and small result files |
| `CLAUDE_WORKLOG.md`, `CODEX_WORKLOG.md` | Full record of every step, decision and test run |

**Not in this repository** (see `.gitignore`): datasets and footage (`data/` media, `DEMO_VIDEOS/` clips), model weights (`artifacts/`), local stores (`storage/` — incident database, evidence, uploaded videos), backups, upstream project snapshots (`third_party/` except its manifest) and environments/caches.

## Install

Requirements: Windows 10/11, Python 3.11, an NVIDIA GPU with a current driver (CPU works but is slow), Node.js 20+ only for the browser-alarm tests and the blockchain demo.

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
# Install the CUDA build of torch/torchvision for your driver first: https://pytorch.org/get-started/locally/
pip install -r requirements.txt
```

Then place the model weights under `artifacts/models/` exactly as listed in `artifacts/MODELS.md`, and check each SHA-256 (`Get-FileHash -Algorithm SHA256 <file>`). The own fight model and the demo replays check their fingerprints when loaded; the live models record theirs with each saved alert. Demo clips go in `DEMO_VIDEOS/` as listed in `DEMO_VIDEOS/verification.json` and `RULES_DEMOS.json`; they are hash-checked before playback.

## Model weights

The model weights (about 1.9 GB) are not in this repository because of their size. Download **RoadWatch_models.zip**
from the team Google Drive folder and unzip it into the project root, so the files end up under `artifacts/models/`
(for example `artifacts/models/accident.pt`). To check that every file listed in `artifacts/MODELS.md` is there, run
this in the project root; it prints nothing when all files are present:

```powershell
Select-String artifacts\MODELS.md -Pattern '^\| `([^`]+)`' | ForEach-Object { $f = "artifacts\models\" + $_.Matches[0].Groups[1].Value; if (-not (Test-Path $f)) { "MISSING $f" } }
```

Demo mode replays saved detector results and works without the weights; Live monitor and re-running a detector need them.

## Run the dashboard

```powershell
.\scripts\run_dashboard.ps1 -Python .\.venv\Scripts\python.exe
```

Open http://localhost:8501. Use `-Restart` to reload after code changes and `-Port 8502` if the port is taken.

### Sign-in, roles and audit log

RoadWatch uses a **local demo sign-in gate**, not enterprise authentication. It is designed for one operator on one
Windows laptop; it has no identity provider, centralized account administration or separation between the laptop
administrator and the person running the demo.

Create an account with MFA (required for `admin` and `operator`):

```powershell
.\scripts\set_login.ps1 -Python .\.venv\Scripts\python.exe -Mfa
```

Enter a username, role, and hidden password twice. Scan the printed `otpauth` URI or QR image with Google
Authenticator, then enter the current code to confirm enrollment. The enrollment code is consumed; wait for the next
code before signing in. To enroll an optional-MFA `viewer` or `auditor`, use the same command. Existing accounts can
be updated by running setup again. `storage/auth.json` (git-ignored) contains salted PBKDF2 password hashes and
**plaintext base32 TOTP secrets**; protect the laptop and this file.

Roles:

- `admin`: all dashboard actions, user setup, Access log viewing/verification, and log-head anchoring.
- `operator`: live/alert/demo viewing, acknowledgement, evidence anchoring and evidence verification; no Access log.
- `auditor`: read-only dashboard access, evidence/log verification, and Access log viewing; cannot anchor the log.
- `viewer`: read-only live, alerts and demo views.

Five wrong sign-in attempts lock the username for 30 seconds. Signed-in sessions expire after 15 minutes without a
full app rerun; set `ROAD_SESSION_IDLE_MINUTES` to change this. The one-second live chart runs as a Streamlit fragment
and does not keep the session alive.

The git-ignored `storage/access_log.sqlite3` records sign-ins, failures, lockouts, sign-outs, denied actions and
section views. New rows use `prev_hash`/`row_hash` chaining; rows from before the chain was added remain legacy rows.
The Access log page has **Verify log integrity** to check the local chain. Its append-only SQLite triggers deter
ordinary edits, but a laptop administrator can still alter or delete the database.

To anchor the log head, start the local Hardhat node (`.\scripts\run_blockchain_node.ps1`), initialize the ledger
under **Details → Evidence ledger**, then use **Anchor log on blockchain** on the Access log page as an admin.
Admins and auditors can use **Verify log against blockchain**. Only the derived log-head hash and related hash keys
are committed on-chain; usernames, log rows, evidence files and footage stay local. The local chain can reset, so a
reset makes old receipts unverifiable until a new ledger is initialized. See [the security upgrade note](docs/security-upgrade.md).
For a safe tamper demo, run `.\scripts\demo_security.ps1 -Python .\.venv\Scripts\python.exe` (or pass
`-EvidenceFile` and `-AccessLogDatabase`); it appends a byte and flips a row only in copies under
`work/security-demo-tampered/`.

After sign-in, click **Sound on** in Demo mode as before (browsers need a click for sound). (Without `-Python`, the
script uses the original development machine's interpreter path.)

Tests:

```powershell
python -m unittest discover -s tests -p "test*.py"
cd blockchain; npm ci; npm test
```

The Python suite needs the packages in `requirements.txt` and some local model, footage and data files described above.
A source-only checkout without those dependencies or files is not a full validation environment. The blockchain suite
uses its locked Node dependencies (`npm ci`) before `npm test`.

## Model results

Frozen test sets were held out from training and from every choice (model, epoch and threshold were all chosen on validation). Clips are 2–4 s windows; several windows can share one original recording, shown as "recordings".

| Anomaly | Model | Use | Validation F1 | Frozen test | Precision | Recall | F1 | TP/FP/TN/FN | Clips (recordings) |
|---|---|---|---:|---|---:|---:|---:|---|---|
| Fight | R(2+1)D-18, 2 s, + street negatives (run `20261020T090129666898Z`, threshold 0.50) | Offline candidate | 83.2% | Street fight (UCF-Crime) | 100.0% | 87.0% | **93.0%** | 20/0/36/3 | 59 (14) |
| Accident | R(2+1)D-18, 4 s, v3 (run `20261020T143059165725Z`, threshold 0.70) | Offline candidate | 84.0% | Traffic camera (TAD) | 73.1% | 87.5% | **79.7%** | 49/18/113/7 | 187 (39) |
| Accident | same model | Offline candidate | 84.0% | Street accident (new footage) | 89.7% | 74.3% | **81.2%** | 26/3/96/9 | 134 (32) |
| Accident | `accident.pt` (third-party YOLO) | **Live alarms** | — | not measured | — | — | — | — | — |
| Fight | violence detector + classifier (third-party ONNX) | **Live alarms** | — | not measured | — | — | — | — | — |
| Possible weapon | YOLOv8n (experimental, confidence 0.30) | Opt-in live combined escalation only; boxes remain labelled possible weapon | 51.4% (P 78.3%, R 38.2%, boxes) | none | — | — | — | — | 441 images, 1 camera |

Against the 90% target: fight is below target (recall 87%), accident is below the 80% floor on the traffic-camera test. The live alarms still use the third-party models, which have no frozen-test score; on 247 reviewed TAD validation clips the live accident model alarmed on 1 of 160 accidents. Superseded candidates and their scores are listed in the dashboard under **Details → every model with counts**.

**Test reuse (honest count).** Each frozen test was scored once per validation-chosen candidate, but over the project several candidates were scored:

| Frozen test | Times scored across candidates |
|---|---:|
| Street fight (UCF-Crime, 59 clips) | 3 |
| Traffic-camera accident (TAD, 187 clips) | 6 |
| Street accident (134 clips) | 4 |

Because the tests have been seen several times, the latest scores are slightly optimistic and are not a fresh independent assessment. Small tests also move by about 0.5–2 percentage points per clip.

## Data sources

Datasets include TAD (TADBench), UCF-Crime, SCFD, SCVD, the ACCIDENT benchmark, TU-DAT, UA-DETRAC, MOTChallenge (MOT15/17/20), Street Scene, URFD, UMN, Overhead Traffic Anomalies, Seville staged CCTV and others. **None of them is redistributed here.** Several are non-commercial (CC BY-NC-SA) or research-only, and some have unresolved footage rights. Pretrained third-party models keep their publishers' terms. Full inventory, licences, counts and exclusions: [`DATA_SOURCES.md`](DATA_SOURCES.md); upstream code sources: `third_party/source-manifest.json`.

## Demo steps

1. Start the dashboard (above) and open **Demo mode**.
2. Click **Sound on** (browsers block audio until you click; **Test sound** checks the speakers).
3. Pick a clip and press play. When a saved detection is reached, **ANOMALY DETECTED: <type>** appears beside the video, the siren sounds until **Silence alarm**, and the chart adds a red marker. **Show chart** hides the chart.
4. Clips with a qualifying incident/normal pair: accident, wrong-way, fight (own trained model), plus rule-based restricted zone, fall and crowd surge ("rule-based, demo-tuned, not measured"). Show the normal clip too: it stays quiet.
5. For live inference: **Live monitor → Upload a video as live camera**. Read the trust warning, enable file selection, choose a clip, then choose **I trust this video — proceed** to save it locally. **Cancel and clear video** clears the selected file. RoadWatch does not detect deepfakes or AI-generated content, so proceed only with a source you trust. Then optionally select demo detectors and click **Start camera**. Saved alert evidence can be fingerprinted on the local Hardhat chain from the Alerts queue; this checks byte integrity, not video authenticity. Or add a webcam/stream. See `DEMO_VIDEOS/README.md` for OBS Virtual Camera steps and clips to avoid.

What does **not** work yet: stopped vehicle, mugging and stampede (only a crowd-surge proxy exists).

## Known limits

- Frozen tests are small (tens to a few hundred 2–4 s clips) and have been scored several times (above); other camera types are untested.
- The live alarms use third-party models with unknown training data and no frozen-test score; the better offline candidates are not yet used for live alarms.
- Falls, stopped vehicles, wrong-way, crowd risk and restricted zones are rules or experimental models without a frozen accuracy test. The demo-tuned rules were tuned on one chosen pair each; on the live path (about 3 samples per second, normal pose settings) the fall and crowd rules did not fire on their own demo clips.
- Mugging has no classifier. Crowd risk is an uncalibrated index, not a stampede probability. A restricted zone is a drawn polygon, not knowledge of real permissions.
- The possible-weapon detector is experimental: one staged data source, one validation camera, no frozen test, misses most weapons and boxes ordinary objects. Live monitoring can optionally raise a review alarm only after repeated possible-weapon detections and the configured crowd state remain elevated for five seconds. This does not prove an object is a weapon or that it caused crowd behavior. Offline road-video replay remains non-alarming.
- Alarms are review candidates. Evidence stores boxes only. No emergency service, SMS or e-mail is connected.
- Camera stream URLs are kept in the session only and are never shown, because they can contain credentials.
