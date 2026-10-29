# Fight model compatibility test

Run from the road-surveillance PowerShell terminal:

```powershell
.\scripts\run_fight_demo.ps1
```

This processes the first ten seconds of the upstream demo on CPU. Read `storage/evidence/fight_smoke.json` for scores. It does not create a source preview, send alerts, or dispatch responders. Model weights are already downloaded into `artifacts/models/fight`; all three sizes and published release SHA-256 digests passed verification. Sources are recorded in `fight-weight-provenance.json`.

ONNX Runtime 1.30.0 was added to the existing Python environment without replacing PyTorch or OpenCV. This compatibility adapter does not use the upstream OpenCV trackers, so opencv-contrib-python was not installed. Full upstream tracking has not been tested or integrated.

The detector produces feature vectors, and the classifier scores eight sampled features over a temporal window. The adapter uses the upstream sampling interval `int(FPS * 2.5 / 8)`, with a minimum of one frame. At 30 FPS, this is every nine frames. It waits for eight genuine features; it does not repeat features to fabricate a full window for short clips.

The ONNX input is `[batch, 3, 320, 256]`. Preprocessing uses the upstream helper with width 256 and height 320. The upstream code passes OpenCV BGR images without RGB conversion, despite README descriptions of RGB. This adapter reproduces the code path; the training color convention has not been independently verified. Scores should not be treated as calibrated probabilities.

Verified October 2, 2026: both models loaded and produced finite scores; ten seconds of upstream demo generated 34 feature samples and 27 classified windows. Maximum fight score was 0.7552; no window exceeded the upstream 0.8 threshold. This confirms inference compatibility, not whether the clip was correctly classified. No ground-truth annotation or road-rage evaluation has been performed. Physical fighting does not establish motive.

To test another excerpt later, use `-Start` in seconds and `-Seconds` (at most 30). Do not choose thresholds by hunting for desired test outcomes.

Attribution: https://github.com/NgMQuang/Lightweight-YOLO-based-real-time-violence-detection-on-CPU . The upstream MIT license is preserved in `third_party/fight-detection/LICENSE`. Preprocessing helper is imported from the downloaded source; other adapter code is newly written.
