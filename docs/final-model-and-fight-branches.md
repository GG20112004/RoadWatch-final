# Final teammate checkpoint and independent fight branches — October 13, 2026

The project owner confirms that the downloaded Intelligent-HADS checkpoint is final and is the same checkpoint associated with the teammate's reported 80%. This confirmation is saved in `storage/teammate_evaluation/model-status.json`, alongside the three existing model-file fingerprints. The weights, class order, preprocessing and live alert gates are retained. The 80% remains teammate-reported provenance; the matching class-wise benchmark report, source split and evaluation protocol have not been supplied. It is not displayed as measured RoadWatch/camera accuracy.

## What is working in the saved examples

A new comparison aligns the existing standalone fight detector's stored scores with the default-cadence pose branch on exactly the same four original sources and sample timestamps. Source/manifest/model fingerprints are checked, and numeric alert decisions must reproduce the stored claims. The comparison records candidate attribution rather than averaging uncalibrated scores.

| Reviewed video | Existing fight detector | Final teammate pose branch | Candidate contributor |
|---|---|---|---|
| Walking, no fight | No candidate; peak 0.451 | Unavailable, no scored window pair | None |
| Highway traffic, no fight | No candidate; peak 0.195 | Unavailable | None |
| Busy traffic, no fight | No candidate; peak 0.253 | Unavailable | None |
| Full source fight compilation | Candidate; peak 0.916 | No candidate; two scored windows below threshold | Existing fight detector |

The standalone detector's two-sample policy first confirms at **33.9 source seconds**. The whole-compilation positive reference does not establish the actor or correctness of that particular instant. Its positive decision demonstrates why the separate detector is retained alongside the pose model: unavailable/below-threshold pose output is not a veto. This is already the independent live-branch behaviour; no new ensemble or emergency-dispatch policy is installed.

The standalone detector's stored inference report is from October 8, while the pose report is from October 13. This new check replays saved numeric scores, without new inference, cameras, source-frame recording, evidence/database writes, sirens or external requests. The older detector report lacks inference-code fingerprints, so matching current source/model assets does not prove identical current preprocessing code. Results are labelled historical saved-score development evidence. Refresh the original evaluation if that inference path is changed.

There is one positive compilation and three reused negative development videos. Training overlap is unknown, actor/event-time references are absent, and no independent accuracy or calibrated-probability claim is made. The comparison does not replace the existing general evaluation report or inflate unavailable pose decisions into successful negative classifications.

## Dashboard behaviour

Open **Evaluation → Teammate falls and fights → Final checkpoint and existing fight detector — saved results**. The table identifies which branch produced a candidate; the selected video's timeline plots both scores separately, leaving unscored pose times blank. Changed confirmation/report/model/code/source bytes hide stale results.

The live per-camera pose table now separates **Highest-scoring class** from **Alert score gates**. A fighting score around 0.46 can be the largest class without satisfying the 0.8 gate. Score-gate status alone does not claim two-window temporal confirmation or an already dispatched alert. Confirmed candidates continue through the existing review queue and manually silenced alarm. The final model is still the saved optional per-camera setting; its weights are not retrained or replaced.

The [person-crop experiment](teammate-person-crops.md) remains offline. It forms 50 windows on normal walking, all with fighting as the highest class, and raises no 0.8-gated candidate. Its six real-input checks match the original TFjs graph and inspected normalization, so no translation mismatch was found in those cases. Actual training/evaluation provenance and labelled fall/fight/normal data remain needed to explain weak class separation on these inputs.

```powershell
.\scripts\run_fight_branch_comparison.ps1
```

This command uses the existing saved evaluations and creates only `storage/teammate_evaluation/fight-branch-comparison.json`. It does not run a camera or either model. The three new software checks cover source/time alignment, false cached positive claims, sampling gaps and retaining unavailable pose output without vetoing the other branch.

All **181 Python tests passed**. Actual-data AppTest verified four aligned rows, the detector-only positive, unavailable pose controls, final-confirmation text and timeline selection. A simulated final-confirmation fingerprint change hides the comparison without editing data. A generated numeric camera-display check verified that a highest fighting score of 0.46 appears as fighting with **Below 0.8**, without opening a camera or creating an alert. These UI/software checks are separate from detection accuracy.
