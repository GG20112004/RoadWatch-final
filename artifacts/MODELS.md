# Model weights (not in this repository)

Weights stay on the development machine under `artifacts/models/` and are excluded by `.gitignore`. This list lets anyone with the files check they have exactly the same ones (`sha256sum <file>` or `Get-FileHash -Algorithm SHA256 <file>` on Windows). Third-party weights keep their publishers' licences; see `DATA_SOURCES.md` and `third_party/source-manifest.json`.

Results for each model, with honest test-reuse counts, are in the README.

| File | Size | Role | SHA-256 |
|---|---:|---|---|
| `accident.pt` | 21.5 MB | Live alarms — third-party accident YOLO (training data unknown) | `2c75218e3acc597b93310a13af94b3472eb43e8bee852d81f3eefcbc9612f456` |
| `comparison/detr/model.safetensors` | 158.8 MB | Offline — pinned DETR accident comparison | `9925eccd073b8fb7663ea231cf2205fe96fb0138d1cb1d29417995725a0618f3` |
| `detrac-expanded/20261012T185159Z/weights/best.pt` | 5.9 MB | Vehicle-detector experiment (UA-DETRAC) — best epoch | `54210f19753390727441a61ccd9f1a5427dc2242066880b2a0d0c6a445f47f74` |
| `detrac-expanded/20261012T185159Z/weights/last.pt` | 5.9 MB | Vehicle-detector experiment (UA-DETRAC) — last epoch | `d0fe3cea225e8cc0e485169aa21dbef473d9193ebea122ec0dd218e1e8f80c6b` |
| `detrac-pilot/20261012T173117Z/weights/best.pt` | 5.9 MB | Vehicle-detector experiment (UA-DETRAC) — best epoch | `9dba8ff08149314c5c51d8c6378bc6930f11a093033089991d5ce89e73f3501e` |
| `detrac-pilot/20261012T173117Z/weights/last.pt` | 5.9 MB | Vehicle-detector experiment (UA-DETRAC) — last epoch | `92458c96ef2c48ce1f38fe052f3a7fe62f47323de06e2f74a11786ffcce55d2f` |
| `fight/temporal_classifier.onnx` | 0.0 MB | Live alarms — third-party fight temporal classifier (ONNX) | `933c7163415cc8cf5fe763009f90b2e8aa1d42b010cec469918441f1e949143b` |
| `fight/violence_yolo.onnx` | 36.3 MB | Live alarms — third-party fight detector (ONNX) | `46deb81202325dd2094fea7a0b3fdfc6e23eaa27d90ab347d837c8d162b5f096` |
| `road_objects_yolov8n.pt` | 6.2 MB | Live — people/vehicle tracking (YOLOv8n, COCO) | `31e20dde3def09e2cf938c7be6fe23d9150bbbe503982af13345706515f2ef95` |
| `road_pose_yolov8n.pt` | 6.5 MB | Live — pose keypoints for fall checks (YOLOv8n-pose) | `c6fa93dd1ee4a2c18c900a45c1d864a1c6f7aba75d84f91648a30b7fb641d212` |
| `teammate_movenet/group1-shard1of3.bin` | 4.0 MB | Teammate model — MoveNet pose (TF.js shard) | `67b47c89fdec3307e0523e7e9854ea762e7e8f332c71e7a255d94eff96b37f7c` |
| `teammate_movenet/group1-shard2of3.bin` | 4.0 MB | Teammate model — MoveNet pose (TF.js shard) | `44e8bcd60443be39f69c53242324bdf1ef7e19a934816097e00f05792c71baa5` |
| `teammate_movenet/group1-shard3of3.bin` | 1.0 MB | Teammate model — MoveNet pose (TF.js shard) | `bebbeadc125f787f07948865c88d1a998d9f3fc1f67e1ecaa7e76f8e5fdf8bf0` |
| `teammate_movenet_native/movenet.bin` | 18.0 MB | Teammate model — MoveNet pose (OpenVINO) | `0a77ee6bfe187824527236470cb8ca8ef1ee2a998612f407edeb9bfc002e858f` |
| `teammate_movenet_native/movenet.xml` | 0.4 MB | Teammate model — MoveNet pose (OpenVINO graph) | `074e9fe79313d1f36965f62507100ae18b4d9b590c315913ccc85fc32890f2ef` |
| `training/resnet18-f37072fd.pth` | 44.7 MB | Pretrained backbone (torchvision ResNet-18, ImageNet) | `f37072fd47e89c5e827621c5baffa7500819f7896bbacec160b1a16c560e07ec` |
| `training/runs/20261019T042334001106Z/candidate.pt` | 0.6 MB | Early frame-model experiment — not in the results table | `2d0c44cf51e15167b085fcb05569fc45e46063bcf5fe3d35bbf75285e9f63016` |
| `training/runs/20261019T042524017370Z/candidate.pt` | 0.6 MB | Early frame-model experiment — not in the results table | `53e02a6f9e12e279a03bdffbf065313f032b8dd16b5ec9ab5f60300932e8657b` |
| `training/torch_hub/hub/checkpoints/r2plus1d_18-91a641e6.pth` | 120.3 MB | Pretrained backbone (torchvision R(2+1)D-18, Kinetics-400) | `91a641e6c2ab531d1aca5f4321b4d802ec5c3babc15df855cdb6e39c6a1107c8` |
| `training/video_runs/20261019T045743503175Z/candidate.pt` | 119.6 MB | Early video-model experiment — not in the results table | `2f8eba1bf8a8067f3b50a49437d10f561ca5e81050b3ec9d84f635e282b7e8d8` |
| `training/video_runs/20261019T050352221767Z/candidate.pt` | 119.6 MB | Early video-model experiment — not in the results table | `050269f4124af38a1195090e72f3168aa0568a838bd733e1f94f03e830365a50` |
| `training/video_runs/20261019T064927035614Z/candidate.pt` | 119.6 MB | Fight R(2+1)D 2 s — superseded | `af7da0487933e0ef12eaeaa6d1af81d1fbaa8d57f7682b2e2e0567f405d46121` |
| `training/video_runs/20261019T162224260893Z/candidate.pt` | 119.6 MB | Accident R(2+1)D 2 s — superseded | `48e306fcce3db70d408762584a89d4775ed1845d4272a1a3bfca619260f59535` |
| `training/video_runs/20261019T170505609852Z/candidate.pt` | 119.6 MB | Accident R(2+1)D 4 s — superseded | `53fab4e2b5bdb601e4b3757814a4e3d2fdf3116bf6316e88ec1a55ef9bef8cfe` |
| `training/video_runs/20261020T085434862308Z/candidate.pt` | 119.6 MB | Accident 4 s + street negatives — superseded | `72a8cfce058f9eba8447d7cea3898770c65f8551138e1914c91d17c041ee4e23` |
| `training/video_runs/20261020T090129666898Z/candidate.pt` | 119.6 MB | Fight 2 s + street negatives — **current offline candidate** (threshold 0.50); also the "own fight model" in demos | `a0ab7579a54a9ec789d16c9513fdbf860495ca822c1a42903946b5fe9b20a240` |
| `training/video_runs/20261020T094805233342Z/candidate.pt` | 119.6 MB | Accident 4 s, street test held out — superseded | `447743464048029df0f50a0ceebd42b3f0404b41fe1547ac46570d8e4d95e65c` |
| `training/video_runs/20261020T143059165725Z/candidate.pt` | 119.6 MB | Accident 4 s v3 — **current offline candidate** (threshold 0.70, chosen on validation) | `64fe3db88eff88a50cfb278cf6a81454ac5d07c28b860df3aeb81267f1dd144e` |
| `training/video_runs/20261020T144226946909Z/candidate.pt` | 119.6 MB | Accident 4 s v4 — not chosen on validation; frozen tests never scored | `b1a4caaaff25066eb3fc2e9d571c770f2b27a3ff0a573f84a378e2388330203c` |
| `training/video_runs/20261020T151516649338Z/candidate.pt` | 119.6 MB | Fight 2 s + extra street fights — candidate, not current | `10b970c612d42114169d07c91d0ff0962ca779dc037a80746ebc61d16950200b` |
| `weapon/20261021T143734Z-init/coco_yolov8n_init.pt` | 6.2 MB | Weapon run initialisation (COCO YOLOv8n) | `31e20dde3def09e2cf938c7be6fe23d9150bbbe503982af13345706515f2ef95` |
| `weapon/20261021T143734Z/weights/best.pt` | 5.9 MB | EXPERIMENTAL possible-weapon detector (boxes only, never alarms; conf 0.30) | `07945f8642432db2ac23e7655e745b63932a7292737e8dcec88f0c16542426bb` |
| `weapon/20261021T143734Z/weights/last.pt` | 5.9 MB | Experimental weapon run — last epoch (not used) | `a839ae8a256274f63f106fef8de1e92c3ac48e7043e31177c70aed28f21351dd` |

33 files. Hashes computed on 22 October 2026.
