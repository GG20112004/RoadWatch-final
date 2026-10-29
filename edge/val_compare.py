"""Compare video-model candidates on ONE validation set (Claude, 20 Oct 2026).

Candidates trained on different manifests report validation on different window sets, so their numbers are not
comparable. This scores each run's selected checkpoint on the val windows of one manifest, with the same eval
transform and 0.5 threshold. Validation only: it never reads a frozen test.
Usage: python -m edge.val_compare --manifest data/training/<m>.json --runs <run_dir> [<run_dir> ...]
"""
import argparse
import json
from pathlib import Path

import torch
from torch import nn

from edge.train_video import WindowDataset, evaluate
from shared.training_data import ROOT, load_ready


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--manifest', type=Path, required=True)
    parser.add_argument('--runs', type=Path, nargs='+', required=True)
    args = parser.parse_args()
    manifest = load_ready(args.manifest, ROOT)
    classes = manifest['classes']
    rows = [w for w in manifest['windows'] if w['split'] == 'val']
    data = WindowDataset(rows, classes, train=False, seed=0)
    device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    from torchvision.models.video import r2plus1d_18
    out = {}
    for run in args.runs:
        checkpoint = torch.load(ROOT / run / 'candidate.pt', map_location='cpu', weights_only=False)
        model = r2plus1d_18(weights=None)
        model.fc = nn.Sequential(nn.Dropout(.5), nn.Linear(model.fc.in_features, len(classes)))
        model.load_state_dict(checkpoint['state_dict'])
        loss, metrics = evaluate(model.to(device), data, classes, device)
        out[str(run)] = {'val_loss': round(loss, 4), **{k: (round(v, 4) if isinstance(v, float) else v)
                                                       for k, v in metrics[classes[0]].items()}}
    report = {'manifest': str(args.manifest), 'val_windows': len(data), 'results': out}
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
