# Additional fall and normal-lying checks — October 14, 2026

The torso-scale experiment now has a check on four additional camera-0 sequences from the official [UR Fall Detection source](https://fenix.ur.edu.pl/~mkepski/ds/uf.html). Its rule hashes, settings and selection were recorded in `data/evaluation/urfall-additional/frozen-plan.json` before download/inference. No threshold, normalization, pose quality gate or tracking setting was tuned after observing these new results.

The selection is `fall-03`, `fall-04`, `adl-10` and `adl-11`: the next two fall sequences and the first two previously unused ADL sequences with publisher lying-posture references. These are different sequences from the same staged indoor dataset, with reused room settings and unknown participant/training independence. They are not an independent-subject or road/street benchmark.

## Inputs and results

The bounded download transferred **398,162,990 bytes** of original RGB ZIP archives, clocks and posture references. All source PNGs decode without extracting frame folders. Four separate H.264 research previews retain the source frame count and are fingerprinted; inference uses original lossless pixels and exact publisher timestamps. The original four-sequence manifest and previous results are preserved.

Both existing and experimental rules replay the same tracked objects and reliable numeric poses. All eight replays completed: **1,822 decoded frames and 399 inference samples**. The existing rule's cached decisions reproduce exactly before comparison.

| Sequence | Publisher category | Source duration | Existing rule, current / faster | Frozen torso rule, current / faster |
| --- | --- | --- | --- | --- |
| fall-03 | Fall | 7.207s | No warning / no warning | No warning / no warning: missed |
| fall-04 | Fall | 3.170s | No warning / no warning | Candidate at 1.501s / candidate at 1.301s |
| adl-10 | Daily activity | 9.968s | No warning / no warning | No warning / no warning |
| adl-11 | Daily activity | 9.969s | No warning / no warning | No warning / no warning |

The frozen candidate detects **one of two additional falls** at each rate, with no warnings on either new normal lying-on-bed clip. This is a useful additional-sequence result, but the miss remains explicit. It does not establish a general accuracy percentage or justify installing the change in live cameras.

## Coverage and missed case

The normal controls have usable poses during their lying-reference intervals. At the faster rate, `adl-10` has usable poses in 33/33 sampled depth lying-reference frames; `adl-11` has 30/33. At the current rate, those counts are 9/10 and 7/10. Thus their quiet output is not explained entirely by absent poses. These are contextual **depth frame references**, not independently verified RGB posture/onset annotations, and usable poses alone do not establish tracking correctness.

`fall-03` remains missed at both rates. Its cached trace contains a lost upright anchor around 6.255s, sparse reliable horizontal torso observations, and projected hip coordinates that do not satisfy the required recent downward drop. Some later poses on the floor appear upright under the 2D geometry. Faster sampling alone therefore does not solve this case. No threshold was lowered and no source label was changed to hide the miss.

The assistant inspected eight predetermined, roughly evenly spaced RGB frames per sequence; the source-assisted review is saved in `docs/additional-fall-source-review.json`. Selected normal-control frames show sitting/reclining on a bed, while the publisher labels remain the formal references. This review does not claim continuous video confirmation, exact event boundaries, intent or medical cause.

## Dashboard and reproduction

Open **Evaluation → Teammate falls and fights → Additional fall and normal-lying recordings — frozen rule check**. The panel shows both rates, candidate times, missed falls, usable-pose counts and contextual lying coverage. Select a sequence and enable **Show additional research video**. Changing source, model, code, frozen plan or numeric-cache fingerprints hides stale results.

The results are already saved in `storage/teammate_evaluation/additional-falls.json`, with versioned reports/numeric caches under `storage/teammate_evaluation/additional-falls/`. To reload the dashboard:

```powershell
.\scripts\run_dashboard.ps1 -Restart
```

To repeat inference using prepared input:

```powershell
.\scripts\run_additional_fall_check.ps1 -SkipPreparation
```

Use `-PrepareOnly` for source/previews only. An uncached preparation is bounded to 512 MiB in total and 160 MiB per archive. It configures the existing preparer in its own CLI process; original preparation defaults/files are not edited. Frozen rule changes cause refusal rather than silently reusing this check.

The final teammate CNN–LSTM is unchanged and **not evaluated by this additional pose-rule check**. No training, live camera, main incident write, physical sound, blockchain entry or external emergency request was invoked. Four new software tests cover frozen-plan changes, operational misses/control warnings and lying coverage without missing-data or multi-person inflation. Actual-data dashboard checks cover both rates, all four previews, the explicit missed fall and stale-cache hiding.

The full Python suite passed **198 tests**. The missed reference is displayed as an evaluation warning, so it remains visible without being mistaken for a camera-configuration error. These checks verify software behavior and provenance, not general detection accuracy.

## Next work

Keep the candidate offline. Add normal floor-lying/exercise and crowded/occluded controls, investigate the missed fall's pose geometry without tuning on a claimed test set, and measure real camera sampling/load before adoption. Bed-lying controls do not cover all normal horizontal movement. The separate final model and existing live rules remain preserved.
