# Shared incident list: saved-result replay

Run `.\scripts\run_incident_demo.ps1` from the road project. It reads `accident_smoke.json` and `fight_smoke.json`, creates candidate event groups, writes `storage/incidents.json`, and inserts them into `storage/incidents.sqlite3`. Detectors do not run in this step. These inputs come from two different videos, labelled as distinct replay sources; this is not a shared-camera live pipeline yet.

Candidate samples are grouped only when adjacent in time and above the relevant threshold. Negative, unknown and skipped-time samples break a group. Accident uses score >= 0.6; fight uses score > 0.8 as in the tested adapters. Single-sample groups remain visible. The conservative grouping policy can split one physical incident into several candidate groups. Group count is not a count of confirmed accidents, and event grouping has not been evaluated.

Verified October 2: three accident samples became two candidate groups at 0.00–0.20 seconds and 1.40 seconds; no fight groups arose. Running the same import again inserted zero duplicate rows. Seven tests cover grouping, time gaps, unknown input, threshold boundaries, invalid input and persistent deduplication.

Identifiers use source-video hash, camera/replay label, detector version, grouping policy and boundaries. A changed model, source or event boundary can yield new records; this is retry deduplication for the same replay, not general live incident matching. Existing database rows and creation timestamps are preserved. SQLite creation time is import time, not occurrence time or alert time.

Each record includes a relative video time, uncalibrated score, model identifier, candidate status, evidence reference and local evidence hash. Camera location and real occurrence time are unknown. Accident evidence points to the whole blank-canvas smoke GIF; fight evidence is currently numeric predictions only. No trimmed fight clip is available. No local hash is called a blockchain verification. No emergency requests or acknowledgements are sent or created.

The legacy fight report does not embed a model hash. Its adapter is known to have used the downloaded release-v2 assets, so this local replay labels it with the saved weight provenance. Future general imports need model identifiers attached when inference runs rather than inferring them from current assets.
