"""Offline fine-tuning of a Kinetics-pretrained R(2+1)D-18 video model (Claude, 19 Oct 2026).

Why: the frozen ImageNet ResNet18 + LSTM pilot (edge/train_temporal.py) scored at
chance on SCFD because per-frame photo features do not capture human motion.
R(2+1)D-18 is pretrained on Kinetics-400 human actions and sees motion directly.

Reads the same reviewed manifest format (shared/training_data.py). Train/val only;
the trainer never touches 'test' rows. Writes a NEW versioned run folder; it never
replaces live models, thresholds or alert policy.
"""
import argparse
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import random

import cv2
import numpy as np
import torch
from torch import nn

from shared.incidents import sha256_file
from shared.training_data import ROOT, load_ready, digest_manifest

RUNS = ROOT / 'artifacts/models/training/video_runs'
WEIGHT_CACHE = ROOT / 'artifacts/models/training/torch_hub'
CACHED_FRAMES = 32   # frames decoded per window, spanning it uniformly
CLIP_FRAMES = 16     # frames the model sees
RESIZE = (128, 171)  # (height, width) from the official weights' transforms
CROP = 112
MEAN = torch.tensor([0.43216, 0.394666, 0.37645]).view(3, 1, 1, 1)
STD = torch.tensor([0.22803, 0.22145, 0.216989]).view(3, 1, 1, 1)
PREPROCESSING = ('RGB; 32 frames uniformly over the reviewed window; resize 128x171 bilinear; '
                 'train: random 16-frame offset, random 112 crop, random h-flip; '
                 'eval: centre 16 frames, centre crop; Kinetics mean/std')


def decode_window(row):
    """Decode CACHED_FRAMES uniformly spaced frames from the window, sequentially."""
    cap = cv2.VideoCapture(str(ROOT / row['path']))
    try:
        fps, total = cap.get(cv2.CAP_PROP_FPS), cap.get(cv2.CAP_PROP_FRAME_COUNT)
        if not cap.isOpened() or not math.isfinite(fps) or fps <= 0 or total <= 0:
            raise ValueError(f'{row["id"]}: unreadable video metadata.')
        start, end = row['start_seconds'], row['end_seconds']
        if end > total / fps:
            raise ValueError(f'{row["id"]}: window extends beyond the video.')
        targets = np.floor(np.linspace(start, end, CACHED_FRAMES, endpoint=False) * fps).astype(int)
        frames, cursor, last = [], 0, None
        for target in targets:
            while cursor <= target:
                ok, frame = cap.read()
                if not ok:
                    raise ValueError(f'{row["id"]}: incomplete decode at frame {cursor}.')
                last, cursor = frame, cursor + 1
            rgb = cv2.cvtColor(last, cv2.COLOR_BGR2RGB)
            frames.append(cv2.resize(rgb, (RESIZE[1], RESIZE[0]), interpolation=cv2.INTER_LINEAR))
        return torch.from_numpy(np.stack(frames)).permute(3, 0, 1, 2).contiguous()  # C,T,H,W uint8
    finally:
        cap.release()


class WindowDataset(torch.utils.data.Dataset):
    def __init__(self, rows, classes, train, seed):
        self.classes, self.train = classes, train
        self.rng = random.Random(seed)
        self.items = []
        for row in rows:
            if all(row['labels'][c] is None for c in classes):
                continue
            print(f'Decoding: {row["id"]}', flush=True)
            labels = torch.tensor([float(row['labels'][c] or False) for c in classes])
            mask = torch.tensor([row['labels'][c] is not None for c in classes], dtype=torch.float32)
            self.items.append((decode_window(row), labels, mask))

    def __len__(self):
        return len(self.items)

    def __getitem__(self, index):
        frames, labels, mask = self.items[index]
        if self.train:
            # Temporal jitter: either the whole window at stride 2, or a random
            # contiguous half of it at stride 1.
            stride = 2 if self.rng.random() < .5 else 1
            offset = self.rng.randrange(0, CACHED_FRAMES - CLIP_FRAMES * stride + 1)
            idx = list(range(offset, offset + CLIP_FRAMES * stride, stride))
            top = self.rng.randrange(0, RESIZE[0] - CROP + 1)
            left = self.rng.randrange(0, RESIZE[1] - CROP + 1)
            clip = frames[:, idx, top:top + CROP, left:left + CROP]
            if self.rng.random() < .5:
                clip = clip.flip(-1)
        else:
            idx = list(range(0, CACHED_FRAMES, CACHED_FRAMES // CLIP_FRAMES))[:CLIP_FRAMES]
            top, left = (RESIZE[0] - CROP) // 2, (RESIZE[1] - CROP) // 2
            clip = frames[:, idx, top:top + CROP, left:left + CROP]
        clip = (clip.float() / 255.0 - MEAN) / STD
        return clip, labels, mask


def make_model(outputs, device, frozen=('stem', 'layer1', 'layer2')):
    os.environ.setdefault('TORCH_HOME', str(WEIGHT_CACHE))
    from torchvision.models.video import r2plus1d_18, R2Plus1D_18_Weights
    weights = R2Plus1D_18_Weights.KINETICS400_V1
    weight_file = Path(torch.hub.get_dir()) / 'checkpoints' / Path(weights.url).name
    if not weight_file.is_file():
        # torch.hub has no network timeout and can hang forever on a stalled
        # connection; download explicitly with a timeout, retries and hash check.
        import socket, time
        socket.setdefaulttimeout(60)
        weight_file.parent.mkdir(parents=True, exist_ok=True)
        for attempt in range(1, 6):
            try:
                print(f'Downloading pretrained weights (attempt {attempt})', flush=True)
                torch.hub.download_url_to_file(weights.url, str(weight_file), hash_prefix='91a641e6', progress=False)
                break
            except Exception as error:
                print(f'Weight download failed: {error}', flush=True)
                if attempt == 5:
                    raise ValueError('Could not download R(2+1)D-18 Kinetics weights; check internet and retry.')
                time.sleep(10 * attempt)
        socket.setdefaulttimeout(None)
    model = r2plus1d_18(weights=weights)
    model.fc = nn.Sequential(nn.Dropout(.5), nn.Linear(model.fc.in_features, outputs))
    # Freeze early stages: little data, keep general motion filters.
    for name, parameter in model.named_parameters():
        parameter.requires_grad = not name.startswith(tuple(frozen))
    return model.to(device), {'url': weights.url,
                              'sha256': sha256_file(weight_file) if weight_file.is_file() else None}


def evaluate(model, dataset, classes, device):
    counts = {c: {'tp': 0, 'fp': 0, 'tn': 0, 'fn': 0} for c in classes}
    loss_sum, observed, scores = 0., 0., []
    model.eval()
    with torch.inference_mode():
        for x, y, mask in torch.utils.data.DataLoader(dataset, batch_size=4):
            x, y, mask = x.to(device), y.to(device), mask.to(device)
            with torch.autocast(device.type, enabled=device.type == 'cuda'):
                logits = model(x).float()
            loss_sum += float((nn.functional.binary_cross_entropy_with_logits(logits, y, reduction='none') * mask).sum())
            observed += float(mask.sum())
            probability = torch.sigmoid(logits).cpu()
            scores.extend(probability[:, 0].tolist())
            for j, c in enumerate(classes):
                for truth, p, known in zip(y[:, j].cpu(), probability[:, j], mask[:, j].cpu()):
                    if known:
                        prediction = bool(p >= .5)
                        counts[c]['tp' if truth and prediction else 'fn' if truth else 'fp' if prediction else 'tn'] += 1
    result = {}
    for c, count in counts.items():
        tp, fp, tn, fn = (count[k] for k in ('tp', 'fp', 'tn', 'fn'))
        n = tp + fp + tn + fn
        result[c] = {**count, 'accuracy': (tp + tn) / n if n else None,
                     'precision': tp / (tp + fp) if tp + fp else None,
                     'recall': tp / (tp + fn) if tp + fn else None,
                     'f1': 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else None}
    return loss_sum / max(observed, 1), result


def train(args):
    manifest = load_ready(args.manifest, ROOT)
    classes = manifest['classes']
    rows = [r for r in manifest['windows'] if r['split'] in {'train', 'val'}]
    torch.manual_seed(args.seed); np.random.seed(args.seed); random.seed(args.seed)
    device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    print(f'Video fine-tuning on {device}. Offline candidate only; no live replacement.', flush=True)
    data = {s: WindowDataset([r for r in rows if r['split'] == s], classes, s == 'train', args.seed)
            for s in ('train', 'val')}
    frozen = ['stem'] + [f'layer{i}' for i in range(1, args.freeze + 1)]
    model, weights = make_model(len(classes), device, frozen)
    head = [p for n, p in model.named_parameters() if p.requires_grad and n.startswith('fc')]
    body = [p for n, p in model.named_parameters() if p.requires_grad and not n.startswith('fc')]
    optimizer = torch.optim.AdamW([{'params': body, 'lr': args.lr * .1}, {'params': head, 'lr': args.lr}],
                                  weight_decay=1e-2)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=args.epochs)
    scaler = torch.amp.GradScaler(enabled=device.type == 'cuda')
    loader = torch.utils.data.DataLoader(data['train'], batch_size=args.batch, shuffle=True,
                                         generator=torch.Generator().manual_seed(args.seed), drop_last=True)
    folder = RUNS / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    folder.mkdir(parents=True, exist_ok=False)
    history, best, patience = [], float('inf'), 0
    for epoch in range(1, args.epochs + 1):
        model.train()
        loss_sum, observed = 0., 0.
        for x, y, mask in loader:
            x, y, mask = x.to(device), y.to(device), mask.to(device)
            optimizer.zero_grad(set_to_none=True)
            with torch.autocast(device.type, enabled=device.type == 'cuda'):
                logits = model(x).float()
            values = nn.functional.binary_cross_entropy_with_logits(logits, y, reduction='none') * mask
            loss = values.sum() / mask.sum()
            scaler.scale(loss).backward()
            scaler.unscale_(optimizer)
            nn.utils.clip_grad_norm_(model.parameters(), 1.)
            scaler.step(optimizer); scaler.update()
            loss_sum += float(values.sum().detach()); observed += float(mask.sum())
        scheduler.step()
        val_loss, metrics = evaluate(model, data['val'], classes, device)
        history.append({'epoch': epoch, 'train_loss': loss_sum / observed, 'val_loss': val_loss, 'validation': metrics})
        summary = ', '.join(f"{c} acc {m['accuracy']:.3f} P {m['precision'] or 0:.3f} R {m['recall'] or 0:.3f} F1 {m['f1'] or 0:.3f}"
                            for c, m in metrics.items())
        print(f'Epoch {epoch}: train loss {loss_sum/observed:.4f}, val loss {val_loss:.4f} | {summary}', flush=True)
        if not math.isfinite(val_loss):
            raise ValueError('Non-finite validation loss.')
        if val_loss < best:
            best, patience = val_loss, 0
            torch.save({'state_dict': {k: v.detach().cpu() for k, v in model.state_dict().items()},
                        'architecture': 'torchvision r2plus1d_18 + Dropout(.5)/Linear head',
                        'classes': classes, 'clip_frames': CLIP_FRAMES, 'cached_frames': CACHED_FRAMES,
                        'preprocessing': PREPROCESSING, 'pretrained': weights,
                        'manifest_sha256': digest_manifest(manifest), 'seed': args.seed, 'epoch': epoch,
                        'candidate_threshold': .5, 'status': 'Offline candidate only; not approved for live alerts'},
                       folder / 'candidate.pt')
        else:
            patience += 1
        if patience >= args.patience:
            break
    selected = min(history, key=lambda r: r['val_loss'])
    report = {'status': 'Offline video fine-tune; validation selects the checkpoint, not a held-out test',
              'classes': classes, 'manifest': str(args.manifest), 'manifest_sha256': digest_manifest(manifest),
              'pretrained': weights, 'checkpoint_sha256': sha256_file(folder / 'candidate.pt'),
              'torch_version': torch.__version__, 'device': str(device), 'seed': args.seed,
              'epochs_requested': args.epochs, 'batch': args.batch, 'lr_head': args.lr, 'lr_body': args.lr * .1,
              'frozen': frozen, 'preprocessing': PREPROCESSING,
              'train_windows': len(data['train']), 'val_windows': len(data['val']),
              'history': history, 'selected_epoch': selected['epoch'], 'selected_validation': selected['validation'],
              'test_evaluated': False, 'external_alerts': 'disabled',
              'limitations': 'Validation is not a held-out road test. Upstream Kinetics overlap unknown. Uncalibrated scores.'}
    (folder / 'manifest.snapshot.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    (folder / 'report.json').write_text(json.dumps(report, indent=2, allow_nan=False), encoding='utf-8')
    print(f'Selected epoch {selected["epoch"]}: {json.dumps(selected["validation"])}')
    print(f'Candidate and report: {folder}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', type=Path, required=True)
    parser.add_argument('--epochs', type=int, default=25)
    parser.add_argument('--batch', type=int, default=8)
    parser.add_argument('--lr', type=float, default=1e-3)
    parser.add_argument('--patience', type=int, default=6)
    parser.add_argument('--seed', type=int, default=154)
    parser.add_argument('--freeze', type=int, default=2, choices=[0, 1, 2, 3], help='freeze stem + layer1..N')
    args = parser.parse_args()
    if not 1 <= args.epochs <= 100 or not 1 <= args.batch <= 32:
        parser.error('epochs 1..100, batch 1..32.')
    try:
        train(args)
    except ValueError as error:
        print(error)
        return 2
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
