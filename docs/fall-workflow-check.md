# Offline fall evidence, review and alarm check — October 14, 2026

The frozen torso-rule experiment now exercises the existing candidate recorder, evidence renderer, review persistence and alarm code. It replays the **399 cached numeric observations** from the earlier four-sequence additional-fall check. There is no fresh inference, download, frame decoding, model training or live-rule installation. Source, model, code, plan, cache and prior-report fingerprints must match, and both baseline and experimental decisions must reproduce before integration runs.

## What happened

Eight source/rate replays reproduce the saved decisions. `fall-04` produces a possible-fall candidate at **1.501s at the current target rate** and **1.301s with every-third-frame sampling**. These are two replays of the same consumed research fall, not independent detections. `fall-03` remains missed at both rates. Both publisher-normal bed-activity sequences remain quiet; their earlier pose-coverage limits still apply.

Each confirmed candidate saves one tracked-person box on a blank canvas in a separate versioned test directory. Both **SHA-256 evidence fingerprints verify**, the derived-pixel palette is checked, and appending bytes to a copy changes its fingerprint while leaving the original intact. These GIFs contain one coordinate-only observation at confirmation, not skeleton animation, source pixels or pre/post movement. That limited view cannot independently establish that a fall occurred.

Repeated confirmation saves do not insert duplicate incidents. Two automated test acknowledgements persist after database reload; duplicate acknowledgements preserve the original reviewer. The records retain the offline mode, experiment name, source path/fingerprint/group and sampling policy in their scene configuration. Their binary rule score of 1.0 means the gates were satisfied, not 100% accuracy or incident probability.

The actual browser alarm JavaScript receives each replay's confirmation packets with an explicitly mocked audio device. Both positive replays trigger exactly at confirmation, with no earlier tone; repeated packets do not restart the siren. The latch survives a six-hour **simulated clock jump**, then stops on manual Silence. Old packets remain suppressed after Silence. The other six source/rate replays have no alarm because they have no rule candidate; this includes the missed fall and must not be interpreted as safety.

Physical speakers, browser autoplay, live camera timing, real emergency dispatch and blockchain transactions are **not tested** here. Automated review does not confirm incident truth or measure human response time. Your teammate's final CNN–LSTM checkpoint and the existing live policies remain unchanged; this pose-rule workflow does not reproduce his reported 80% classifier accuracy.

## View and reproduce

Open **Evaluation → Teammate falls and fights → Fall workflow — offline evidence, review and alarm check**. Expand it to verify the saved dependencies/artifacts and see all eight rows and both evidence images. The closed panel does not read the large research files. A changed test database, evidence, source, model or code fingerprint hides the results. The panel reads saved report snapshots and does not acknowledge incidents, sound an alarm or modify either database.

The latest result is `storage/integration/fall-workflow/latest.json`. Each run has its own SQLite database, evidence, changed copies, alarm inputs/results and report under that directory. The normal incident database is not used. From the project terminal, reproduce with:

```powershell
.\scripts\run_fall_workflow_check.ps1
```

Three additional tests check exact rule-to-alarm confirmation timing, missing/duplicate/misaligned/forged input rejection, and offline evidence/review deduplication. Actual-data dashboard checks cover the expanded eight-row result, both images, selected-tab loading, lazy closed behavior and changed-database hiding. These are integration and provenance checks rather than new detection-accuracy measurements.

The full Python regression suite passed **208 tests in 35.015 seconds**. The original recorder, rule, alert gate and browser alarm files were reused without edits, preserving earlier evaluation fingerprints.
