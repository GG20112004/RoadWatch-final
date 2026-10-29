"""Score a video-model candidate ONCE on a frozen test manifest (Claude, 19 Oct 2026).

Usage:
  python -m edge.eval_video --run artifacts/models/training/video_runs/<UTC> \
      --test data/evaluation/road-fight-test.json
Checks the test file against its .sha256 freeze record, uses the candidate's own
0.5 threshold (never tuned on the test), and writes <run>/test-<testname>.json with
TP/FP/TN/FN, accuracy, precision, recall, F1 and per-window scores. Nothing is trained.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

import torch
from torch import nn

from shared.training_data import ROOT
from edge.train_video import WindowDataset


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--run', type=Path, required=True)
    parser.add_argument('--test', type=Path, required=True)
    parser.add_argument('--threshold-file', action='store_true',
                        help="use <run>/threshold-selection.json (chosen on validation by edge.val_threshold)")
    args = parser.parse_args()
    run, test_path = (ROOT / args.run).resolve(), (ROOT / args.test).resolve()
    body = test_path.read_bytes()
    record = test_path.with_suffix('.json.sha256')
    if not record.is_file() or record.read_text().split()[0] != hashlib.sha256(body).hexdigest():
        print('Test manifest is missing its freeze record or has changed since freezing; refusing to score.')
        return 2
    test = json.loads(body)
    checkpoint = torch.load(run / 'candidate.pt', map_location='cpu', weights_only=False)
    classes = checkpoint['classes']
    from torchvision.models.video import r2plus1d_18
    model = r2plus1d_18(weights=None)
    model.fc = nn.Sequential(nn.Dropout(.5), nn.Linear(model.fc.in_features, len(classes)))
    model.load_state_dict(checkpoint['state_dict'])
    device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    model.to(device).eval()
    data = WindowDataset(test['windows'], classes, train=False, seed=0)
    threshold, selection = float(checkpoint.get('candidate_threshold', .5)), None
    if args.threshold_file:
        selection = json.loads((run / 'threshold-selection.json').read_text(encoding='utf-8'))
        from shared.incidents import sha256_file
        if selection['checkpoint_sha256'] != sha256_file(run / 'candidate.pt') or selection.get('frozen_tests_read'):
            print('Threshold selection does not belong to this checkpoint; refusing to score.')
            return 2
        threshold = float(selection['selected_threshold'])
        if threshold < .5:
            print('Thresholds below 0.5 are not allowed.')
            return 2
    rows, counts = [], {'tp': 0, 'fp': 0, 'tn': 0, 'fn': 0}
    with torch.inference_mode():
        for index, window in enumerate(w for w in test['windows'] if w['labels'][classes[0]] is not None):
            clip, label, _ = data[index]
            score = float(torch.sigmoid(model(clip.unsqueeze(0).to(device)).float())[0, 0])
            truth, predicted = bool(label[0]), score >= threshold
            counts['tp' if truth and predicted else 'fn' if truth else 'fp' if predicted else 'tn'] += 1
            rows.append({'id': window['id'], 'truth': truth, 'score': round(score, 4), 'predicted': predicted,
                         'source_group': window['source_group']})
    tp, fp, tn, fn = (counts[k] for k in ('tp', 'fp', 'tn', 'fn'))
    n = tp + fp + tn + fn
    metrics = {**counts, 'n': n, 'accuracy': (tp + tn) / n if n else None,
               'precision': tp / (tp + fp) if tp + fp else None,
               'recall': tp / (tp + fn) if tp + fn else None,
               'f1': 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else None}
    report = {'test': str(args.test), 'test_sha256': hashlib.sha256(body).hexdigest(), 'run': str(args.run),
              'checkpoint_epoch': checkpoint.get('epoch'), 'threshold': threshold,
              'threshold_source': 'validation selection: ' + selection['rule'] if selection else 'checkpoint default',
              'scored_at_utc': datetime.now(timezone.utc).isoformat(), 'metrics': metrics,
              'source_groups': len({r['source_group'] for r in rows}), 'windows': rows,
              'note': 'Window-level (2 s clip) metrics on a frozen street-only test; small n - report with counts.'}
    out = run / (f'test-{test_path.stem}.thr{threshold:.2f}.json' if selection else f'test-{test_path.stem}.json')
    if out.exists():
        print(f'{out.name} already exists: this test was already scored for this candidate; refusing to rescore.')
        return 2
    out.write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps({'metrics': metrics, 'report': str(out)}, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
