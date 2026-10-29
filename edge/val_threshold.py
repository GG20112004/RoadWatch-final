"""Choose a decision threshold for a video-model run on VALIDATION only (Claude, 20 Oct 2026).

Rule (fixed before use, logged in CLAUDE_WORKLOG.md): grid 0.50..0.95 step 0.05 (never below 0.50); pick the
highest validation F1; ties -> higher precision, then lower threshold. Frozen tests are never read here.
Writes <run>/threshold-selection.json (the checkpoint is not modified).
Usage: python -m edge.val_threshold --run <run_dir> --manifest data/training/<m>.json
"""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path

import torch
from torch import nn

from edge.train_video import WindowDataset
from shared.incidents import sha256_file
from shared.training_data import ROOT, digest_manifest, load_ready

GRID = [round(.5 + .05 * i, 2) for i in range(10)]


def metrics(scores, truths, threshold):
    tp = sum(s >= threshold and t for s, t in zip(scores, truths))
    fp = sum(s >= threshold and not t for s, t in zip(scores, truths))
    fn = sum(s < threshold and t for s, t in zip(scores, truths))
    tn = len(scores) - tp - fp - fn
    return {'threshold': threshold, 'tp': tp, 'fp': fp, 'tn': tn, 'fn': fn,
            'precision': tp / (tp + fp) if tp + fp else 0., 'recall': tp / (tp + fn) if tp + fn else 0.,
            'f1': 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else 0.}


def choose(rows):
    return max(rows, key=lambda r: (round(r['f1'], 6), round(r['precision'], 6), -r['threshold']))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--run', type=Path, required=True)
    parser.add_argument('--manifest', type=Path, required=True)
    args = parser.parse_args()
    run = ROOT / args.run
    manifest = load_ready(args.manifest, ROOT)
    classes = manifest['classes']
    windows = [w for w in manifest['windows'] if w['split'] == 'val']
    data = WindowDataset(windows, classes, train=False, seed=0)
    checkpoint = torch.load(run / 'candidate.pt', map_location='cpu', weights_only=False)
    from torchvision.models.video import r2plus1d_18
    model = r2plus1d_18(weights=None)
    model.fc = nn.Sequential(nn.Dropout(.5), nn.Linear(model.fc.in_features, len(classes)))
    model.load_state_dict(checkpoint['state_dict'])
    device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    model.to(device).eval()
    scores, truths = [], []
    with torch.inference_mode():
        for i in range(len(data)):
            clip, label, _ = data[i]
            scores.append(float(torch.sigmoid(model(clip.unsqueeze(0).to(device)).float())[0, 0]))
            truths.append(bool(label[0]))
    grid = [metrics(scores, truths, t) for t in GRID]
    best = choose(grid)
    report = {'run': str(args.run), 'checkpoint_sha256': sha256_file(run / 'candidate.pt'),
              'validation_manifest': str(args.manifest), 'validation_manifest_sha256': digest_manifest(manifest),
              'validation_windows': len(scores), 'rule': 'grid 0.50..0.95 step 0.05; max val F1; ties -> higher precision, lower threshold',
              'grid': grid, 'selected_threshold': best['threshold'], 'selected_validation': best,
              'selected_at_utc': datetime.now(timezone.utc).isoformat(), 'frozen_tests_read': False}
    (run / 'threshold-selection.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    for r in grid:
        print(f"t={r['threshold']:.2f}  P {r['precision']:.3f}  R {r['recall']:.3f}  F1 {r['f1']:.3f}  TP{r['tp']} FP{r['fp']} TN{r['tn']} FN{r['fn']}")
    print('selected', best['threshold'])


if __name__ == '__main__':
    main()
