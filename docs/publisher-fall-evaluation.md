# Publisher-labelled fall diagnostic — October 13, 2026

Four short sequences from the official [UR Fall Detection dataset](https://fenix.ur.edu.pl/~mkepski/ds/uf.html) now test the final teammate checkpoint with genuine RGB inputs. The choice was fixed before inference: camera 0 for `fall-01`, `fall-02`, `adl-01` and `adl-02`. The subset downloaded 252,335,843 bytes, including lossless RGB archives, original timestamps and publisher depth-posture reference files. Source fingerprints and receipts are retained. No full dataset download was attempted.

The publisher distinguishes fall sequences from activities of daily living (ADL). Its depth-posture labels distinguish not lying, falling transition and lying on the ground; they do not provide a verified exact RGB event interval for this check. The dataset is for non-commercial academic use under CC BY-NC-SA 4.0. Cite Kwolek and Kepski, *Human fall detection on embedded platform using depth maps and wireless accelerometer*, Computer Methods and Programs in Biomedicine 117(3), 2014, 489–501, as requested by the dataset authors.

## Fixed checkpoint, two offline rates

The saved normal/fighting/fall model, normalization, pose confidence gates, tracker, 0.8 score threshold, 0.1 class margin and two-window confirmation remain unchanged. Original PNG pixels are decoded directly from ZIP archives in memory; inference uses the publisher's frame timestamps. No frame folders are extracted. Separate per-sequence state prevents histories crossing recordings.

Current target cadence and the upstream extractor's every-third-frame default are compared as predetermined development diagnostics. The checkpoint's actual training cadence is still unknown. Faster sampling is not installed in live cameras.

| Sequence | Publisher category | Source duration | Current reliable-pose run / scored windows | Every-third-frame run / scored windows | Faster-rate fall decision |
| --- | --- | --- | --- | --- | --- |
| fall-01 | Fall | 5.305s | 12 / 0 | 30 / 8 | No candidate: missed fall |
| fall-02 | Fall | 3.637s | 8 / 0 | 24 / 0 | Unavailable: no fall candidate |
| adl-01 | Daily activity | 4.997s | 15 / 0 | 30 / 11 | Fall candidate: false warning |
| adl-02 | Daily activity | 6.017s | 12 / 0 | 30 / 8 | No candidate |

All eight replays decoded **1,200 frames** and sampled **269**. At the current rate, all four clips lack a complete 30-pose score window. They must not be called four correct quiet decisions. At the faster rate, three clips form scoring, but neither fall produces an alert; the daily-activity `adl-01` instead confirms a fall at **4.317s**, with score **0.844**. Its selected review frames show a crouch. The other daily activity has a usable quiet decision. Missing windows in `fall-02` remain unavailable and its missing alert is an operational miss.

In faster `fall-01`, all eight scored windows rank fighting highest, and the highest fall score is 0.207. In `adl-02`, fighting is also the top class in all eight windows, with highest fall score 0.183. Fighting ground truth remains unknown; highest class alone is not a fight alert. No independent accuracy percentage is established by these four indoor, staged sequences, and training overlap/subject independence are unknown.

## Review and dashboard

The assistant inspected six predetermined original RGB frames per sequence. The saved review in `docs/urfall-source-review.json` records source/contact-sheet fingerprints and explicitly limits that review to selected frames. Formal labels come from publisher categories. No continuous-video confirmation, exact RGB onset annotation or mechanical/medical cause is inferred from the thumbnails.

H.264 research viewing copies are available for all four sequences. They are separate from the lossless inference inputs and incident evidence. Their maximum constant-cadence viewing-clock difference from published timestamps ranges from under 1ms to 27.4ms; inference continues to use exact timestamps.

Open **Evaluation → Teammate falls and fights → Publisher-labelled falls — four-sequence offline check**. Choose the rate and sequence, then enable **Show the academic research video**. The panel displays misses, false warnings, unavailable decisions, pose coverage, scored classes and the first failed pose gates. It hides saved results when input/model/code fingerprints differ.

The diagnostic is already completed. To view dashboard changes, use:

```powershell
.\scripts\run_dashboard.ps1 -Restart
```

To reproduce the separate diagnostic with cached sources:

```powershell
.\scripts\run_fall_evaluation.ps1
```

Use `-PrepareOnly` to verify/prepare input and browser previews without inference. The first uncached preparation downloads only the fixed bounded subset. The result is `storage/teammate_evaluation/urfall.json`; the separate dataset manifest is `data/evaluation/urfall/manifest.json`. Existing accident/fight reviews and earlier teammate evaluations are preserved.

No training, live camera, main incident write, physical sound, blockchain record or emergency request was invoked. The final teammate checkpoint is unchanged. Four new software checks cover invalid clocks, posture semantics, unsafe/incomplete archive members and unavailable-decision accounting; actual-data dashboard checks cover both rates, all four preview paths and stale-manifest rejection.

The full Python suite passed **188 tests**. An existing review-filter test was changed to select the queue control by name because the new sampling radio made its positional selector ambiguous; acknowledgement persistence and filtering pass. These are software/integration results, distinct from the missed falls and false warning above.

## Next improvement work

Use longer continuous human recordings with genuine pre-event context, and distinguish missing input coverage from scored class errors. Do not pad short clips with duplicate frames, merge identities, lower thresholds to fit these four examples, or interpret lying/crouching as a confirmed fall. The faster-rate false warning means sampling alone is not a validated solution. The final checkpoint's original test report/extraction settings and separate labelled controls remain needed for a fair comparison; road/street generalization needs its own footage.
