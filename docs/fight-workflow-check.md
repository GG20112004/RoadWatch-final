# Saved-video fight workflow check — October 13, 2026

A fresh bounded replay now verifies the connection from fight inference to a saved candidate, derived evidence, persisted review and the actual alarm code. It uses a separate versioned database. The teammate's final checkpoint and the existing live settings are preserved.

## Result

The input is `data/evaluation/fight-demo-review.mp4`, the existing upstream development compilation. The 24–42 second interval was selected from the earlier saved scores, so it is a targeted integration check rather than an independent accuracy sample. All 540 frames decoded; 60 frames were sampled at 3.333 observations per second.

The existing standalone fight detector reached its unchanged two-consecutive-sample policy at **33.9 seconds**. Its saved candidate spans 33.6–36.9 seconds, contains 12 positive samples and has a maximum uncalibrated score of 0.874. The final teammate pose branch also ran, but formed no usable scored window in this interval; missing pose output did not veto the separate detector.

The candidate produced a **12-frame box animation on a blank canvas**. Only numeric detection regions and tracked object boxes reach the renderer. The original scene is not saved in the evidence, and the displayed boxes do not establish which person was a participant.

- Original evidence SHA-256: `7e6cf110c3a4fc8e366c31c58693aa6e5f9cb77c79c770d6112304105d756f3f`.
- The saved GIF contains the expected blank-background palette and nonblank derived-region pixels.
- An altered copy has a different fingerprint; the original is unchanged. This is a file-integrity check, not blockchain verification or proof of incident truth.
- Acknowledgement persisted in the test database under **Automated offline workflow check**, and repeat acknowledgement was rejected. This exercises storage; it is not a human confirmation of the event.

## Alarm check

The real confirmation packets were passed through the actual JavaScript from `dashboard/alarm_component/index.html`, using a mocked audio device in Node.js. No alarm was triggered before confirmation. The first trigger matched 33.9 seconds, duplicate packets did not start another tone, the latch remained active after a six-hour test-clock jump, and manual Silence stopped it. Replaying the same packet after Silence did not restart it.

No physical audio played. This does not test browser autoplay permission, speakers, a six-hour wall-clock run or live-camera timing. The existing independent alarm-component behavior checks also passed.

## View or reproduce

Open **Evaluation → Teammate falls and fights → Fight workflow — isolated video, evidence and alarm check**. The panel shows the candidate, fingerprint, changed-copy result, alarm checks and derived GIF. It verifies source, model, code and artifact fingerprints before displaying results. Changed input or artifact files hide stale results. Viewing this historical replay does not sound the live alarm.

If the running dashboard needs reloading, use this command from the `road-surveillance` terminal:

```powershell
.\scripts\run_dashboard.ps1 -Restart
```

The completed report is `storage/integration/fight-workflow/latest.json`. Its versioned run is `storage/integration/fight-workflow/20261013T175349378147Z`; the candidate database and evidence are inside that run. There is no need to run inference again just to view it. To reproduce the bounded check:

```powershell
.\scripts\run_fight_workflow_check.ps1
```

Reproduction writes a new versioned test run. It does not modify the main incident database, start a webcam, train or replace a model, send an emergency request, or record a blockchain transaction.

## Validation and remaining work

The full Python suite passed **184 tests**. Focused evidence/recorder checks, actual-data dashboard rendering and a changed-database fingerprint guard passed. The GIF was also visually inspected. The saved fight-branch comparison was regenerated after the recorder gained explicit offline provenance.

The next practical demo check is the user's browser sound Enable/Test/Silence controls with physical speakers. Reliable falls, stationary vehicles and crowd warnings still need appropriate positive/negative recordings and independent evaluation; this workflow check does not improve or establish their detection accuracy. See [the current project brief](project-status.md) for the remaining priorities.
