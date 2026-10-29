# Test an actual anomaly video

Open **Guided live check → Actual anomaly video**. This is the default subtab. It runs the current pretrained accident and fight detectors; the separate artificial-zone demonstration is not part of this replay.

1. Leave **Road accident — T-bone (previously detected)** selected. It is already downloaded. The source authors label it a T-bone accident, and it was previously flagged in our development checks.
2. Optionally open **Watch the selected source video**. **Show video image during detection** displays sampled source images with detector regions while processing.
3. In **Anomaly video alarm**, click **Enable alarm sound**, then click **Start anomaly detection** above it.
4. Watch the actual model scores, threshold chart and video sample. When the automatic siren starts, click **Silence alarm**. It remains latched until Silence or Mute; stopping playback is separate.
5. After the replay ends, inspect the saved suspected accident, its private evidence and fingerprint. Enter a reviewer name to acknowledge it. Only check sound observations that you personally verified, then save the video report.

The current policy requires two consecutive samples: accident score ≥ 0.60 or fight score > 0.80; a gap over 0.7 source seconds resets continuity. Fight needs its temporal warmup. Object presence, overlapping boxes and arbitrary areas do not trigger an alert. No zone, crowd, stalled/wrong-way, fall or optional teammate-pose branch is evaluated on this page. The original model weights, thresholds and main incident database are unchanged.

Choose another existing accident, the upstream fight demonstration, normal walking/traffic controls, or upload an MP4 up to 100 MiB/five minutes. The T-bone default was selected as a known functional example, not an independent benchmark. Other known accident clips have been missed. The upstream fight compilation can take longer before confirming (previous development run first confirmed at 33.9s); quiet output is not proof of normal activity. One positive and one normal control do not establish overall accuracy.

Fresh October 15 QA decodes all **149 frames/19 samples** of the T-bone clip, confirms **Suspected accident at 1.28s**, saves one candidate and verifies its private evidence hash. The normal walking control decodes **433 frames/55 samples** with **zero confirmed candidates and zero alarm packets**. All artificial zones are disabled. No source pixels become saved evidence, webcam is opened, weights are trained/replaced, emergency request is sent or physical-sound claim is made. Numeric results: `work/actual-anomaly-video-qa.json`; isolated versioned reports/evidence/database: `storage/integration/anomaly-video-check/`.

The full suite passes **238 tests** after adding checks for accident pairs, isolated-high suppression, strict fight threshold/warmup, source-clock confirmations, incomplete replay rejection, normal people/overlap suppression, default actual-anomaly UI and competing camera starts. A replay API version check in the Streamlit entry point refreshes only the affected local replay modules once when an older server has cached the previous API. Core live-model and alarm modules are not reloaded on normal reruns. No video, camera or alarm is automatically started by that refresh.
