# Browser video preview fix — October 13, 2026

The two new OTA videos used OpenCV's MPEG-4 Part 2 encoder (`FMP4`/`mp4v`). They decoded correctly for inference, but the in-app browser displayed “Unable to play media,” with its video element stuck at ready state 0. A Python/dashboard render check alone did not establish browser playback.

The dashboard now uses separate H.264/yuv420p copies with fast-start MP4 metadata. All 200 wrong-way and 215 stationary preview frames decode, with the same dimensions and nominal FPS as their original videos. Original source bytes, manifests, labels, capture clocks, model weights and saved inference results are preserved. Hash-bound receipts prevent a changed source or preview from being presented as the verified copy. Other review videos already use H.264 and remain direct inputs to the player.

Review video display is enabled by default, with a **Download review video** button. The wrong-way copy loaded in the actual browser (ready state 4, duration 20s), and keyboard Play toggled playback successfully. Preview time remains nominal MP4 time; the rule replay continues to use original source timestamps. The short stationary preview therefore still has the cadence limitation described in [source preparation](traffic-positive-examples.md).

All **144 Python tests passed**, including preview/source integrity guards and existing dashboard/replay checks. Repeated preparation reuses fingerprint-verified copies.

To rebuild the local copies, run ` .\scripts\prepare_video_previews.ps1` in the project directory. The command finds the project-local FFmpeg bundled by `imageio-ffmpeg==0.6.0` under `tools/video-runtime`, or an FFmpeg executable on PATH; `python -m edge.prepare_video_previews --ffmpeg <path>` accepts an explicit executable. The local package was installed separately without changing the model environment. For another Windows checkout, install that package into `tools/video-runtime` with `uv pip install --python <your-Python-3.11-path> --target tools/video-runtime imageio-ffmpeg==0.6.0` before preparing previews. Keep its bundled attribution/license files when redistributing permitted binaries.
