"""Offline frozen ResNet18 + LSTM pilot. Not connected to live alert thresholds."""
import argparse
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import random

import cv2
import numpy as np
from PIL import Image, ImageOps
import torch
from torch import nn
from torchvision.models import resnet18

from shared.incidents import sha256_file
from shared.training_data import ROOT, MANIFEST, inspect_manifest, load_ready, digest_manifest

BACKBONE = ROOT / 'artifacts/models/training/resnet18-f37072fd.pth'
BACKBONE_SHA256 = 'f37072fd47e89c5e827621c5baffa7500819f7896bbacec160b1a16c560e07ec'
PREPROCESSING = 'RGB; full-frame aspect-fit black letterbox 224x224 bilinear; float32 0..1; ImageNet mean/std'
DEFAULT_FRAMES = 16


class TemporalHead(nn.Module):
    def __init__(self, outputs):
        super().__init__()
        self.lstm = nn.LSTM(512, 64, batch_first=True)
        self.classifier = nn.Linear(64, outputs)

    def forward(self, features):
        sequence, _ = self.lstm(features)
        return self.classifier(sequence[:, -1])


def make_backbone(device):
    if not BACKBONE.is_file() or sha256_file(BACKBONE) != BACKBONE_SHA256:
        raise ValueError('Official ResNet18 backbone is missing or its SHA-256 has changed.')
    model = resnet18(weights=None)
    model.load_state_dict(torch.load(BACKBONE, map_location='cpu', weights_only=True))
    model.fc = nn.Identity()
    return model.to(device).eval().requires_grad_(False)


def preprocess(bgr):
    rgb = Image.fromarray(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB))
    fitted = ImageOps.pad(rgb, (224, 224), method=Image.Resampling.BILINEAR, color=(0, 0, 0))
    values = np.asarray(fitted, dtype=np.float32).transpose(2, 0, 1).copy() / 255.0
    values = (values - np.array([.485, .456, .406], dtype=np.float32)[:, None, None]) / np.array(
        [.229, .224, .225], dtype=np.float32)[:, None, None]
    return torch.from_numpy(values)


def sample_window(row, count=DEFAULT_FRAMES):
    """Decode consecutive source frames, selecting requested times without silent truncation."""
    cap = cv2.VideoCapture(str(ROOT / row['path']))
    try:
        fps, total = cap.get(cv2.CAP_PROP_FPS), cap.get(cv2.CAP_PROP_FRAME_COUNT)
        if not cap.isOpened() or not math.isfinite(fps) or fps <= 0 or total <= 0:
            raise ValueError(f'{row["id"]}: invalid or unreadable video metadata.')
        start, end = row['start_seconds'], row['end_seconds']
        if end > total / fps:
            raise ValueError(f'{row["id"]}: window extends beyond the video duration.')
        indices = np.floor(np.linspace(start, end, count, endpoint=False) * fps).astype(int)
        if len(set(indices)) != count:
            raise ValueError(f'{row["id"]}: window is too short for {count} distinct frames.')
        # Sequential decoding avoids silently inaccurate codec keyframe seeking.
        result, cursor = [], 0
        for target in indices:
            while cursor <= target:
                ok, frame = cap.read()
                if not ok:
                    raise ValueError(f'{row["id"]}: incomplete decode at frame {cursor}.')
                cursor += 1
            result.append(preprocess(frame))
        return torch.stack(result)
    finally:
        cap.release()


def encode_window(backbone, row, device, frames):
    images = sample_window(row, frames)
    with torch.inference_mode():
        # Four images at a time bound GPU memory use on the laptop.
        result = torch.cat([backbone(batch.to(device)).cpu() for batch in images.split(4)]).numpy()
    if result.shape != (frames, 512) or not np.isfinite(result).all():
        raise ValueError('Non-finite or malformed CNN embeddings.')
    return result


def cache_identity(row, frames):
    content = {key: row[key] for key in ('source_sha256', 'start_seconds', 'end_seconds')}
    content.update(frames=frames, backbone_sha256=BACKBONE_SHA256, preprocessing=PREPROCESSING)
    return digest_manifest(content)


def features_for(backbone, row, device, frames):
    cache = ROOT / 'storage/training/features' / (cache_identity(row, frames) + '.npz')
    if cache.is_file():
        with np.load(cache, allow_pickle=False) as saved:
            features = saved['features']
        if features.shape != (frames, 512) or features.dtype != np.float32 or not np.isfinite(features).all():
            raise ValueError(f'Invalid feature cache: {cache}')
        return torch.from_numpy(features)
    features = encode_window(backbone, row, device, frames)
    cache.parent.mkdir(parents=True, exist_ok=True)
    temporary = cache.with_suffix('.npz.part')
    with temporary.open('wb') as stream:
        np.savez_compressed(stream, features=features)
    temporary.replace(cache)
    return torch.from_numpy(features)


def make_dataset(rows, classes, backbone, device, frames):
    examples = []
    for row in rows:
        if all(row['labels'][c] is None for c in classes):
            continue
        print(f'Extracting: {row["id"]}', flush=True)
        features = features_for(backbone, row, device, frames)
        labels = torch.tensor([float(row['labels'][c] or False) for c in classes])
        mask = torch.tensor([row['labels'][c] is not None for c in classes], dtype=torch.float32)
        examples.append((features, labels, mask))
    return torch.utils.data.TensorDataset(*(torch.stack([e[i] for e in examples]) for i in range(3)))


def validation_metrics(model, dataset, classes, device):
    counts = {c: {'tp': 0, 'fp': 0, 'tn': 0, 'fn': 0} for c in classes}
    loss_sum, observed = 0., 0.
    model.eval()
    with torch.inference_mode():
        for x, y, mask in torch.utils.data.DataLoader(dataset, batch_size=8):
            x, y, mask = x.to(device), y.to(device), mask.to(device)
            logits = model(x)
            loss_sum += float((nn.functional.binary_cross_entropy_with_logits(logits, y, reduction='none') * mask).sum())
            observed += float(mask.sum())
            predictions = (torch.sigmoid(logits) >= .5).cpu()
            for j, c in enumerate(classes):
                for truth, prediction, known in zip(y[:, j].cpu(), predictions[:, j], mask[:, j].cpu()):
                    if known:
                        counts[c]['tp' if truth and prediction else 'fn' if truth else 'fp' if prediction else 'tn'] += 1
    result = {}
    for c, count in counts.items():
        tp, fp, tn, fn = (count[k] for k in ('tp', 'fp', 'tn', 'fn'))
        n = tp + fp + tn + fn
        result[c] = {**count, 'accuracy': (tp + tn) / n if n else None,
                     'precision': tp / (tp + fp) if tp + fp else None,
                     'recall': tp / (tp + fn) if tp + fn else None,
                     'f1': 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else None,
                     'always_positive_accuracy': (tp + fn) / n if n else None,
                     'always_negative_accuracy': (tn + fp) / n if n else None}
    return loss_sum / observed, result


def train(args):
    manifest = load_ready(args.manifest, ROOT)
    classes = manifest['classes']
    # Bound this to a pilot; larger datasets should use a streaming feature loader.
    rows = [r for r in manifest['windows'] if r['split'] in {'train', 'val'}]
    durations = [r['end_seconds'] - r['start_seconds'] for r in rows]
    if max(durations) - min(durations) > .001:
        raise ValueError('Pilot windows must have the same reviewed duration; varying durations change motion timing.')
    if len(rows) > 1000:
        raise ValueError('Pilot limit is 1,000 windows; partition the dataset before scaling.')
    torch.manual_seed(args.seed)
    np.random.seed(args.seed)
    random.seed(args.seed)
    device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    print(f'Pilot on {device}; frozen CNN, trainable LSTM. No live model replacement.', flush=True)
    backbone = make_backbone(device)
    datasets = {s: make_dataset([r for r in rows if r['split'] == s], classes, backbone, device, args.frames)
                for s in ('train', 'val')}
    del backbone
    model = TemporalHead(len(classes)).to(device)
    optimizer = torch.optim.AdamW(model.parameters(), lr=.001)
    generator = torch.Generator().manual_seed(args.seed)
    loader = torch.utils.data.DataLoader(datasets['train'], batch_size=8, shuffle=True, generator=generator)
    folder = ROOT / 'artifacts/models/training/runs' / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    folder.mkdir(parents=True, exist_ok=False)
    history, best, patience = [], float('inf'), 0
    for epoch in range(1, args.epochs + 1):
        model.train()
        loss_sum, observed = 0., 0.
        for x, y, mask in loader:
            x, y, mask = x.to(device), y.to(device), mask.to(device)
            optimizer.zero_grad(set_to_none=True)
            values = nn.functional.binary_cross_entropy_with_logits(model(x), y, reduction='none') * mask
            loss = values.sum() / mask.sum()
            loss.backward()
            nn.utils.clip_grad_norm_(model.parameters(), 1.)
            optimizer.step()
            loss_sum += float(values.sum().detach())
            observed += float(mask.sum())
        val_loss, metrics = validation_metrics(model, datasets['val'], classes, device)
        history.append({'epoch': epoch, 'train_loss': loss_sum / observed, 'val_loss': val_loss, 'validation': metrics})
        print(f'Epoch {epoch}: train loss {loss_sum/observed:.4f}, validation loss {val_loss:.4f}', flush=True)
        if not math.isfinite(val_loss):
            raise ValueError('Training produced a non-finite validation loss.')
        if val_loss < best:
            best, patience = val_loss, 0
            torch.save({'state_dict': {k: v.detach().cpu() for k, v in model.state_dict().items()},
                        'classes': classes, 'frames': args.frames, 'preprocessing': PREPROCESSING,
                        'backbone_sha256': BACKBONE_SHA256, 'manifest_sha256': digest_manifest(manifest),
                        'seed': args.seed, 'epoch': epoch, 'candidate_threshold': .5,
                        'status': 'Offline candidate only; not approved for live alerts'}, folder / 'candidate.pt')
        else:
            patience += 1
        if patience >= 5:
            break
    report = {'status': 'Trained offline pilot; validation used for checkpoint selection, not held-out test',
              'classes': classes, 'manifest_sha256': digest_manifest(manifest), 'backbone_sha256': BACKBONE_SHA256,
              'checkpoint_sha256': sha256_file(folder / 'candidate.pt'), 'torch_version': torch.__version__,
              'device': str(device), 'seed': args.seed, 'frames': args.frames, 'window_seconds': durations[0],
              'preprocessing': PREPROCESSING,
              'history': history, 'selected_epoch': min(history, key=lambda r: r['val_loss'])['epoch'],
              'test_evaluated': False, 'external_alerts': 'disabled',
              'limitations': 'Uncalibrated window-level scores. No source-overlap audit against upstream ImageNet/teammate data. No localization, crowd-crush probability or deployment accuracy claim.'}
    (folder / 'manifest.snapshot.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    (folder / 'report.json').write_text(json.dumps(report, indent=2, allow_nan=False), encoding='utf-8')
    print(f'Candidate and report: {folder}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', type=Path, default=MANIFEST)
    parser.add_argument('--check', action='store_true', help='Check data; do not train.')
    parser.add_argument('--epochs', type=int, default=20)
    parser.add_argument('--frames', type=int, default=DEFAULT_FRAMES)
    parser.add_argument('--seed', type=int, default=154)
    args = parser.parse_args()
    if not 1 <= args.epochs <= 100 or not 8 <= args.frames <= 64:
        parser.error('epochs must be 1..100 and frames 8..64.')
    if args.check:
        manifest = json.loads(args.manifest.read_text(encoding='utf-8'))
        report = inspect_manifest(manifest)
        path = ROOT / 'storage/training/readiness.json'
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(report, indent=2), encoding='utf-8')
        print(json.dumps({**report, 'issues': report['issues'][:12],
                          'total_issues': len(report['issues']), 'full_report': str(path)}, indent=2))
        return 0 if report['ready'] else 2
    try:
        train(args)
    except ValueError as error:
        print(error)
        return 2
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
