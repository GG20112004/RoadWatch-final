# Accident model diagnosis and isolated comparison

October 14 update: [the fresh eight-clip paired comparison](accident-paired-recheck.md) now includes both previously reviewed normal vehicle clips. DETR still detects four of five accidents but produces one normal-traffic false warning; current/alternative development clip accuracy is 50%/75%. The earlier six-clip result below is historical. The candidate remains offline and the unchanged live model has substantial misses. All 216 Python checks and paired-result dashboard QA pass.

## Baseline after label review — October 3, 2026

The reviewed walking clip is negative for both accident and fight. With the five publisher-labelled accident gallery clips, the existing YOLO accident model scores TP 1, FP 0, TN 1, FN 4: 33.3% whole-clip accuracy, 20% recall and 33.3% F1. Precision is 100% from only one positive prediction; it does not establish reliable emergency detection. All six videos belong to development, model training overlap is unknown and the only negative is a pedestrian scene. There is no independent test result. Fight has one known negative and no known positive, so fight accuracy remains unavailable.

The controlled input-size experiment uses the exact 347 saved sample positions, the same weights, the same 0.6 threshold and the same two-consecutive-sample policy. The 640-input run reproduces every baseline score within 0.0001 and all decisions. Changing only the input size to 1280 still flags just one of five accident videos.

| Development video | Maximum score, 640 | Maximum score, 1280 | Candidate at either size |
| --- | ---: | ---: | --- |
| Head-on | 0.000 | 0.000 | No |
| Rear-end | 0.373 | 0.456 | No |
| Sideswipe | 0.000 | 0.429 | No |
| Single-vehicle | 0.000 | 0.000 | No |
| T-bone | 0.635 | 0.616 | Yes |
| Walking, reviewed negative | 0.219 | 0.000 | No |

A zero here means no extracted accident detection above the 0.1 extraction floor. It does not mean the model's raw logits were identically zero. The checkpoint's recorded training arguments are YOLOv8s, 25 epochs, image size 640 and pretrained=False. These arguments do not prove the cause of its misses. This experiment rules out input size alone as a remedy on this subset. Recorded variant timing is not a fair speed benchmark: the first variant includes warm-up and the variants were alternated.

Run `scripts/run_accident_diagnostic.ps1` from the project root to reproduce the experiment after a current evaluation run. Numeric results are saved in `storage/evaluation/accident_diagnostic.json`.

## Published candidate and reproducibility

The separate candidate is [hilmantm/detr-traffic-accident-detection](https://huggingface.co/hilmantm/detr-traffic-accident-detection), revision `38c6660dd2563da5eaf8ba62481b78ebec2fd5d6`. Its model metadata identifies Apache-2.0; this does not determine rights for its training data or our evaluation videos. The model card does not supply a numerical independent accuracy result. No publisher accuracy claim is used as our project accuracy.

The 166,496,880-byte safetensors checkpoint has SHA-256 `9925eccd073b8fb7663ea231cf2205fe96fb0138d1cb1d29417995725a0618f3`. Configuration, image processor and model card are also pinned and hash-checked in `edge/compare_accident.py`. Assets live under `artifacts/models/comparison/detr`; the existing accident weights are preserved.

The [publisher's reference application](https://huggingface.co/spaces/hilmantm/detr-traffic-accident-detection/blob/a9e0edfceb524d2eadeb95cdd7bbea1a34637efd/app.py) was inspected, not executed. Our adapter follows its RGB still-image input path using the published image processor: shortest side 800, longest at most 1333, ImageNet normalization. See the [DETR processor documentation](https://huggingface.co/docs/transformers/v4.44.2/en/model_doc/detr). Generic backbone initialization downloads are disabled because the full verified checkpoint supplies its trained backbone tensors. Loading must have no missing, unexpected or mismatched parameters; inference uses local assets only.

Published class IDs 0 and 1 both say accident; ID 2 says vehicle. We retain that mapping, select the maximum accident score and save separate scores for every class ID. We do not silently relabel ID 0. The publisher's image demo uses NMS; this numeric maximum-score comparison does not draw boxes or measure their localization. Same-class NMS retains the top score used here.

The experiment uses the exact saved development sample positions, RGB preprocessing, an extraction floor of 0.1, threshold 0.6 and the existing two-sample/gap policy. The publisher demo's 0.5 threshold is not substituted. Model scores are uncalibrated and need not be comparable across architectures; this is a fixed-policy development experiment, not proof that 0.6 is an optimal DETR operating point. No threshold search, training or live-model replacement occurs. It saves numeric output in `storage/evaluation/accident_comparison.json`, leaving `latest.json`, the production incident database and emergency request state unchanged.

## Saved candidate result — October 3, 2026

The actual GPU comparison completed on all 347 saved sample positions. Every checkpoint parameter loaded without missing, unexpected or mismatched keys. The DETR candidate produced TP 4, FP 0, TN 1, FN 1: 80% accident recall, 83.3% whole-clip accuracy and 88.9% F1 on this six-video development subset. All extracted accident scores came from published class ID 1; no class ID 0 detection exceeded the extraction floor. The original evaluation report remains the active YOLO baseline; the candidate has not been installed in the live monitor or dashboard accuracy display.

| Video | Existing YOLO candidate | DETR candidate | DETR maximum accident score |
| --- | --- | --- | ---: |
| Head-on | No | Yes | 0.967 |
| Rear-end | No | No | 0.796 |
| Sideswipe | No | Yes | 0.973 |
| Single-vehicle | No | Yes | 0.892 |
| T-bone | Yes | Yes | 0.992 |
| Walking, reviewed negative | No | No | 0.000 |

The rear-end clip's high maximum did not produce two consecutive threshold-passing samples, so it remains a missed positive under the fixed confirmation rule. The rule was not relaxed after seeing this result.

Accuracy alone is especially misleading here: predicting accident for all six clips would also score 5/6 (83.3%) because five clips are positive. The meaningful preliminary improvement is recovering three previously missed accident clips while leaving the one reviewed negative unflagged. This does not establish a normal-traffic false-alert rate. Comparing models on these clips makes them a model-selection development set, not an independent test set.

The offline comparison took 46.3 seconds including 2.3 seconds of model loading. It did not include concurrent fight inference or paced live capture; it is not a live FPS measurement. All 56 existing Python tests passed after adding the isolated comparison tools. Those tests verify pipeline behavior, not the candidate's real-world accuracy.

## Reproduce the comparison

The comparison assets and extra libraries were prepared on this laptop. Run from the VS Code terminal at the road-surveillance root:

```powershell
.\scripts\run_accident_comparison.ps1
```

For a fresh setup, download the pinned candidate assets with `-PrepareOnly`. Install the seven comparison packages in an isolated target folder using the working Python environment; these commands do not replace its PyTorch or other installed packages:

```powershell
$comparisonPython = 'C:\Users\Shree Gowri\Documents\Codex\2026-09-29\files-pasted-by-the-user-i\outputs\hospital-surveillance\.venv\Scripts\python.exe'
$env:UV_CACHE_DIR = Join-Path (Get-Location) '.uv-cache'
uv pip install --python $comparisonPython --target artifacts\comparison_dependencies --no-deps transformers==4.44.2 timm==1.0.9 huggingface-hub==0.24.7 tokenizers==0.19.1 safetensors==0.4.5 regex==2024.9.11 tqdm==4.66.5
.\scripts\run_accident_comparison.ps1 -PrepareOnly
.\scripts\run_accident_comparison.ps1
```

The target uses the existing torch, torchvision, NumPy, Pillow, requests and supporting packages. It is not a complete standalone environment for another laptop. Stop live camera monitoring during offline comparisons. A published processor deprecation warning may appear without preventing inference.

Before adopting a candidate, add reviewed normal vehicle traffic and more accident examples; then freeze the model and policy and evaluate separate original videos assigned to test. Fight needs its own known positive and negative examples. Do not reuse this model-selection set as independent evidence for a 90% deployment claim.
