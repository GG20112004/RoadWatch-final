# RoadWatch dashboard

Updated 22 October 2026. Open http://localhost:8501/ after running `.\scripts\run_dashboard.ps1` from the project root.

- **Live monitor:** choose a camera; Start camera is explicit. For a video upload, read the trust warning, enable file selection, and explicitly proceed or cancel and clear the selected file. This is a user confirmation, not a deepfake detector. Source preview, real-time scores and existing alarm controls remain available.
- **Alerts:** select a candidate to view its derived evidence, matching score history if retained, integrity details and acknowledgement. Missing historical samples are stated; a peak is never drawn as a fabricated timeline.
- **Evidence ledger:** an authorized user can anchor the saved candidate evidence hash to the local Hardhat chain and verify it later. The original uploaded video stays local; the chain hash shows whether the selected evidence bytes changed, not whether the video is authentic or the alert is correct.
- **Demo mode:** select one of the five fingerprint-checked DEMO_VIDEOS files and press play. Expected alarm times are from saved verification, not a fresh run. Wrong-way is ~13.5 s on the video player / 15.73 s on the original camera clock. Playback does not trigger an alarm or run a model. The experimental weapon example never alarms.
- **Details:** model P/R/F1 and TP/FP/TN/FN, validation/test counts, saved test reuse, known limits, weapon experiment, previous tools and guided inference workflow.

The headline metrics belong to offline candidates. Live alarms still use the existing third-party detectors. Accident remains below the 80% floor; fight recall remains below the 90% target. Optional weapon boxes have validation-only results and remain experimental.

Backups and rollback: `backups/codex-dashboard-20261021T160918Z/` contains the original dashboard/, shared/ and tests/ with SHA manifests. No weights, thresholds, edge inference code or saved evaluation results were changed.

Verification: 274 tests passed with a canonical project-local TEMP/TMP directory; 220 protected files matched their initial SHA-256 values. See work/dashboard-takeover/completion.json and CODEX_WORKLOG.md.
