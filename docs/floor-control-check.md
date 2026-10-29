# Normal floor activity and the missed fall — October 14, 2026

Two previously unused daily-activity sequences, `adl-31` and `adl-32`, were selected from the official [UR Fall Detection Dataset](https://fenix.ur.edu.pl/~mkepski/ds/uf.html). Their publisher lying-posture references make them useful controls for normal floor-level movement. The source is for non-commercial academic use under CC BY-NC-SA 4.0; its citation is saved in the manifest. These are staged indoor sequences, with unknown participant and checkpoint-training independence, rather than a road benchmark.

The source selection, existing/torso rule hashes and new box-collapse parameters were recorded before downloading these controls and running inference. Settings were not retuned after their results. The bounded download transferred **150,120,652 bytes**, and four complete replays decoded **900 frames** with **199 inference samples**. Inference reads the original PNG archives with exact publisher clocks; the two fingerprinted H.264 videos are separate research previews. Earlier manifests and evaluation outputs are preserved.

## Results and usable coverage

The existing rule, frozen torso experiment, loose box-collapse experiment and guarded box-collapse experiment all raised **zero warnings** on both controls at both sampling rates. The existing rule's cached decisions reproduce exactly.

| Publisher ADL sequence | Current-rate usable lying-reference samples | Faster-rate usable lying-reference samples | Warnings in each rule at either rate |
| --- | --- | --- | --- |
| adl-31 | 0 / 7 | 0 / 26 | 0 |
| adl-32 | 1 / 9 | 11 / 26 | 0 |

**The first sequence is not a successful observed normal-lying check:** it has no usable poses in that reference interval. The second has partial coverage. Quiet output with absent or sparse poses cannot establish reliable rejection of normal floor activity. The table uses published depth-frame posture references as context; it does not assert independently verified RGB posture or onset boundaries. Multiple usable people in one frame do not multiply the sampled-frame coverage count.

The assistant inspected eight predetermined, approximately evenly spaced original RGB frames per sequence. They show standing, lowering toward the floor, supported or lying movement and later rising. The notes and contact-sheet fingerprints are saved in `floor-control-source-review.json`. This is a selected-frame review, not continuous video verification or a claim about intent, injury or medical cause. Formal labels remain the publisher ADL categories.

## Why the missed fall is not fixed yet

The earlier `urfd-fall-03` miss was examined using its unchanged faster-rate numeric pose cache. A deliberately loose box-collapse hypothesis requires two recent upright observations, a substantially shorter and wider current box, a reliable current pose and two confirming observations. Track loss and large timing gaps clear state. A guarded version additionally refuses anchors touching the image border.

The loose version confirms at **6.561s**, using an upright anchor at **5.133s** whose box touches the image border. Its current/anchor box-height ratio is 0.334 and current pixel aspect ratio is 1.186. The guarded version raises **no candidate**. Thus the apparent recovery depends on a clipped anchor and **does not establish a reliable fix**. Image perspective, partial visibility and intentional floor movement can change box geometry. This consumed development case was used for diagnosis, not a new held-out fall result.

All experimental rules remain offline. The final teammate CNN–LSTM weights, live detection rules, camera sampling and earlier thresholds are unchanged. This check does not run the teammate classifier or verify its owner-reported 80% accuracy.

## Dashboard and reproduction

Open **Evaluation → Teammate falls and fights → Missed fall diagnosis and normal floor-activity controls**. Select a sampling rate to see warnings and lying-reference coverage, then a sequence and the research-preview checkbox. Source, plan, code, model, numeric-cache and diagnostic-dependency fingerprints guard the panel; changed inputs hide stale results.

The camera panel also shows a **Fall input coverage** hint when an enabled fall or teammate branch has fresh tracked person boxes at the image border. It asks for shoulders, hips and legs to remain visible. A box touching the border indicates uncertain visibility; this hint is not a pose-quality score or accuracy measurement. Stale, interior-box and disabled-check snapshots do not show it.

Evaluation now computes only the selected subtab, using the installed Streamlit 1.64.0 tab-state API. Opening a tab still performs its full provenance checks; unrelated camera/form reruns no longer read all fall research archives. The initial full regression attempt exposed nine 10-second dashboard timeouts. A tab-selection regression checks that only selected content runs and that selecting another tab evaluates its content.

Results are already saved in `storage/teammate_evaluation/floor-controls.json`, with a versioned report and numeric cache. To reproduce using cached sources from the project PowerShell terminal:

```powershell
.\scripts\run_floor_control_check.ps1 -SkipPreparation
```

Use `-PrepareOnly` for source/previews only. Uncached preparation is bounded to 384 MiB total and 160 MiB per archive. The original preparer is configured in an isolated CLI process; its defaults are preserved. A changed frozen rule causes refusal.

No training, camera start, main incident write, physical audio, blockchain transaction or external request occurs. Six new software tests cover box confirmation, clipped-anchor rejection, continuity and person-border visibility. Dashboard checks exercise both rates, both research previews and stale-cache hiding; generated camera snapshots exercise visibility and suppression without opening hardware. Software checks do not establish general fall accuracy.

After the tab-loading correction, the full suite passed **205 tests in 79.874 seconds**. The actual selected teammate tab also renders the floor controls and coverage warning. The first failed regression log is retained separately from the passing final log in `work/`.

Next, use clear full-body positives and normal floor controls with observed coverage, then check actual camera cadence/load before adopting any rule change. Keep the remaining miss and weak coverage visible in the demonstration.
