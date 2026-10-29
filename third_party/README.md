# Downloaded upstream projects

These folders are complete GitHub source ZIP snapshots, including files tracked in each downloaded snapshot. They are not Git clones and contain no Git history. No upstream application was executed and no upstream requirements were installed as part of the download.

| Folder | Source | Purpose |
|---|---|---|
| accident-detection | https://github.com/Udith-creates/Intellignet-Traffic-Incident-Detection | Accident model and traffic dashboard reference |
| fight-detection | https://github.com/NgMQuang/Lightweight-YOLO-based-real-time-violence-detection-on-CPU | Fight detector and ONNX inference reference |
| road-sms-alerts | https://github.com/rhalbhavi/Road-Incident-Detection-and-SMS-Alert-System | Dashboard and notification workflow reference |

`source-manifest.json` records the exact commits, archive hashes, extracted file counts and GitHub-detected licenses. Upstream license files and README files are preserved. The accident project's detected license is unavailable; inspect reuse terms before redistributing its assets.

Source download does not automatically download externally linked model weights, datasets, submodules or GitHub release assets. Fight model availability is the next check. Any original credentials/configuration should be replaced before use. Notification components have not been connected to our prototype.

Inspect these as reference projects. Integrate tested components into our own `edge/`, future backend and dashboard instead of installing all three requirements files into the verified GPU environment.
