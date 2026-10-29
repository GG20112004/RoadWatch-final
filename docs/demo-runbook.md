# RoadWatch demonstration guide — October 14, 2026

RoadWatch is a working integration prototype with experimental detection. The final teammate checkpoint is preserved. Its owner-reported 80% is not an independently reproduced RoadWatch accuracy, and the 90% target has not been achieved. Show the measured results and misses alongside the working pipeline.

## Open and check the project

In VS Code, choose **File → Open Folder** and open:

```text
C:\Users\Shree Gowri\Documents\Codex\2026-10-01\hospital-surveillance-prototype-solo-project-target\outputs\road-surveillance
```

Open **Terminal → New Terminal**. If needed, set the terminal location with:

```powershell
Set-Location -LiteralPath 'C:\Users\Shree Gowri\Documents\Codex\2026-10-01\hospital-surveillance-prototype-solo-project-target\outputs\road-surveillance'
.\scripts\run_demo_readiness.ps1
```

The completed local check finds all **three core file groups** and both optional groups. It only checks nonempty files, including the fight model's external data file and the optional teammate environment/weights. It does not load models, verify fingerprints, run a GPU calculation, open cameras or inspect browser audio. If a core file is reported missing/empty, restore that component before starting inference. The report is saved at `storage/demo-readiness/latest.json`.

## Dashboard, camera and sound

For actual accident/fight detection on saved footage, use **Guided live check → Actual anomaly video**, enable its alarm, then **Start anomaly detection**. The downloaded T-bone example is selected by default; normal controls and MP4 upload are also available. This uses the existing models and has no artificial zones. See [the short anomaly-video guide](actual-anomaly-video.md).

For a guided input → test alert → private evidence → acknowledgement check without making your own recording, use **Guided live check → Existing project video**. The downloaded walking clip is selected by default; MP4 upload and webcam options are also available. See [the short guide](guided-check.md). It exercises a temporary person-zone rule, separately from accident/fight evaluation and the main queue.

Run:

```powershell
.\scripts\run_dashboard.ps1
```

Keep that terminal running and open [the dashboard](http://localhost:8501/). If RoadWatch is already running, refresh the page. The wrapper recognises its own existing process. Use `-Restart` when a restart is needed; stop active camera work first.

1. Open **Project progress**. It shows current file availability, fresh-camera count, browser-reported alarm state, feature scope and the manual checklist. **Refresh demo status** rechecks the session. A configured but inactive laptop camera correctly shows `0/1` fresh cameras. File presence is not a successful model-runtime check.
2. In **Cameras**, select **Show camera image locally** if you want the memory-only preview, then **Start camera**. Confirm that frames and recent processing FPS appear. Ordinary movement demonstrates capture/tracking connectivity. Multiple configured sources are supported, but simultaneous physical/network-camera performance remains unverified.
3. For optional fall checks, keep shoulders, hips and legs visible. A person box touching the image edge produces a visibility hint. The teammate branch needs 30 reliable poses for one tracked person; unavailable input is not a correctly normal decision. Existing pose rules and the final model have observed misses. The new torso-rule experiments stay offline.
4. Click **Enable alarm sound**, then **Test sound**. Listen to the siren and click **Silence alarm** to stop it. This manually checks audibility and the controls; it does not test anomaly detection. The normal candidate alarm stays latched until Silence or Mute. Browser-reported enabled/latched state alone cannot prove that speakers played sound.

Physical sound and a fresh camera candidate reaching storage still require a manual live check. The automated fight/fall workflows execute actual alarm JavaScript with mocked audio and keep their records in separate test databases. Their results are shown under **Evaluation → Teammate falls and fights** and do not add test incidents to the normal queue.

## Evidence, review, responses and blockchain

For a saved candidate in **Incident queue**, inspect its source/mode and evidence, then enter a local reviewer name and choose **Acknowledge review**. Refresh and confirm that the acknowledgement remains. Evidence contains boxes or skeletons on a blank canvas, never recorded source pixels. Rule confirmations may contain only one box observation. These limited views and their hashes do not prove an incident occurred.

Use the candidate's local police/ambulance simulation form after review. Supply a demonstration landmark where required, then show the request in **Emergency simulation** and its queued/accepted/completed timeline. These are local simulations; there is no real emergency contact.

For a blockchain demonstration, open a second project terminal and run:

```powershell
.\scripts\run_blockchain_node.ps1
```

Leave it running. Use **Evidence ledger** to initialise the local test contract, then the selected candidate's **Record evidence on local blockchain** and **Verify against current local blockchain** controls. Verification compares the current evidence bytes with the running chain. A saved receipt alone is not current verification. The chain resets when its node restarts; no real funds are used.

## Explain the implementation and limits

The pipeline is camera/video → OpenCV → pretrained detectors and per-camera tracking/history → confirmation rules → SQLite candidate and private evidence → dashboard review → local response simulation and optional local blockchain hash.

Main tools are PyTorch/Ultralytics YOLO for accident/object/pose inference, ByteTrack for identities, ONNX Runtime for the separate fight detector/classifier, MoveNet and the teammate's final CNN–LSTM for optional human analysis, Streamlit/Web Audio for monitoring/alarms, Pillow/SHA-256 for derived evidence, and Solidity/Hardhat/ethers for the local ledger. Model scores, rule indices, evidence integrity and measured accuracy are different quantities.

The dashboard's feature table now distinguishes available integration, experimental rules, manual mugging review and simulated emergency requests. Current falls, stationary vehicles and crowd danger have important reliability gaps. In particular, the crowd index is not a calibrated stampede percentage. One development wrong-way target warned; broader validation remains needed. Vehicle-box overlap is context, never an automatic collision trigger.

Remaining priorities are representative labelled positives/normal controls and separate original-recording splits; better accident/fall/crowd/stationary performance; physical-camera load/disconnection and fresh-alert persistence checks; actual speaker confirmation; source attribution, final report and presentation. Real test notifications need an owned destination and credentials. See `project-status.md` and each evaluation panel for the actual scoped evidence.

## Software validation

New checks cover missing/empty core files, optional-file separation, stale/future/stopped camera suppression, stream-credential omission, browser-state handling and evidence-write errors. Full-dashboard QA uses an isolated database, displays the actual local file groups and inactive camera status, and checks that Refresh leaves camera/model/audio inactive. These checks do not establish physical-camera or detection accuracy.

The full Python suite passed **213 tests in 38.231 seconds**. The actual file preflight found all three core and both optional groups. Fresh-camera and speaker testing remains manual; zero configured cameras in the CLI describes its lack of a browser session, not a check of the running dashboard.
