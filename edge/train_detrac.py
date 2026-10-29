"""Short offline vehicle fine-tuning trial; never installs a live checkpoint."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
from time import perf_counter

import torch
from ultralytics import YOLO, __version__ as ultralytics_version

from edge.evaluate_detrac import MODEL, MODEL_SHA256, evaluate
from shared.evaluation import ROOT
from shared.incidents import sha256_file


def train(epochs=20, expanded=False):
    if not 1 <= epochs <= 50:
        raise ValueError('This small pilot supports 1 to 50 epochs.')
    data_root = ROOT / ('data/detrac-expanded' if expanded else 'data/detrac')
    report_root = ROOT / ('storage/detrac-expanded' if expanded else 'storage/detrac')
    manifest_path = data_root / 'manifest.json'
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    if bool(manifest.get('ignore_aware_loss')) != expanded:
        raise ValueError('Training mode differs from dataset ignore-region preparation.')
    baseline_path = report_root / 'baseline.json'
    baseline = json.loads(baseline_path.read_text(encoding='utf-8'))
    if baseline['manifest_sha256'] != sha256_file(manifest_path):
        raise ValueError('Cannot compare with a baseline from different data.')
    if sha256_file(MODEL) != MODEL_SHA256:
        raise ValueError('Initial weights differ from the pinned existing object detector.')
    seen, fingerprints, groups = set(), {}, {'train': set(), 'val': set()}
    for row in manifest['frames']:
        if row['split'] not in groups or row['split'] != manifest['sequences'][row['sequence']]:
            raise ValueError('Incorrect split or recording shared between splits.')
        identity = (row['sequence'], row['frame'])
        if identity in seen:
            raise ValueError('Duplicate source frame in training manifest.')
        seen.add(identity)
        groups[row['split']].add(row['sequence'])
        previous = fingerprints.setdefault(row['sha256'], row['split'])
        if previous != row['split']:
            raise ValueError('Identical source image shared between splits.')
        for field, digest in [('path', 'sha256'), ('prepared_image', 'prepared_sha256'), ('label', 'label_sha256')]:
            if sha256_file(ROOT / row[field]) != row[digest]:
                raise ValueError(f'Training input differs from its manifest: {row[field]}')
    if not all(groups.values()) or groups['train'] & groups['val']:
        raise ValueError('Need separate training and validation recordings.')
    for split in groups:
        expected = ['./images/' + split + '/' + Path(row['prepared_image']).name
                    for row in manifest['frames'] if row['split'] == split]
        if (data_root / f'yolo/{split}.txt').read_text(encoding='utf-8').splitlines() != expected:
            raise ValueError('YOLO image list differs from the validated manifest.')
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    started = perf_counter()
    model = YOLO(str(MODEL))
    device = 0 if torch.cuda.is_available() else 'cpu'
    print(f'Fine-tuning a separate candidate for {epochs} epochs. Source model and camera settings stay unchanged.', flush=True)
    extra = {}
    if expanded:
        from edge.detrac_ignore_loss import IgnoreRegionTrainer
        extra = {'trainer': IgnoreRegionTrainer, 'mosaic': 0, 'mixup': 0, 'cutmix': 0,
                 'copy_paste': 0, 'degrees': 0, 'translate': 0, 'scale': 0, 'shear': 0,
                 'perspective': 0, 'fliplr': 0, 'flipud': 0}
    model.train(data=str(data_root / 'yolo/data.yaml'), epochs=epochs, imgsz=640,
                batch=8 if device == 0 else 2, device=device, workers=0, cache=False,
                project=str(ROOT / ('artifacts/models/detrac-expanded' if expanded else 'artifacts/models/detrac-pilot')), name=stamp,
                optimizer='AdamW', lr0=.001, lrf=.1, freeze=10, seed=154,
                deterministic=True, amp=False, plots=False, save=True, val=True,
                patience=epochs + 1, close_mosaic=min(5, epochs), exist_ok=False,
                verbose=False, **extra)
    directory = Path(model.trainer.save_dir)
    ignore_stats = None
    if expanded:
        criterion = model.trainer.model.criterion
        ignore_stats = {'batches_seen': criterion.batches_seen,
                        'ignored_anchor_visits': criterion.ignored_anchor_visits}
        if not all(ignore_stats.values()):
            raise ValueError('Ignore-region training did not exercise the recorded exclusions.')
    best = directory / ('weights/last.pt' if expanded else 'weights/best.pt')
    if not best.is_file() or sha256_file(MODEL) != MODEL_SHA256:
        raise ValueError('Missing candidate or unexpected change to original live weights.')
    provenance = {'created_at_utc': datetime.now(timezone.utc).isoformat(),
                  'manifest_sha256': sha256_file(manifest_path), 'initial_sha256': MODEL_SHA256,
                  'best_sha256': sha256_file(best), 'best_checkpoint': str(best),
                  'epochs': epochs, 'seed': 154, 'input_size': 640, 'classes': ['vehicle'],
                  'recording_groups': {split: sorted(ids) for split, ids in groups.items()},
                  'image_counts': {split: sum(r['split'] == split for r in manifest['frames']) for split in groups},
                  'preprocessing': manifest['conversion'], 'frozen_backbone_layers': 10,
                  'optimizer': 'AdamW', 'learning_rate': .001,
                  'torch_version': torch.__version__, 'device': torch.cuda.get_device_name(0) if device == 0 else 'CPU',
                  'training_seconds': perf_counter() - started, 'live_models_modified': False,
                  'official_test_used': False,
                  'ignore_aware_loss': expanded,
                  'ignore_loss_statistics': ignore_stats,
                  'ultralytics_version': ultralytics_version,
                  'loss_source_sha256': sha256_file(ROOT / 'edge/detrac_ignore_loss.py') if expanded else None,
                  'augmentation': 'Letterbox only; geometry and colour augmentation disabled' if expanded else 'Upstream YOLO augmentation',
                  'checkpoint_selection': 'Fixed final epoch; ordinary internal mAP does not handle ignored regions and is not used to select this checkpoint.' if expanded else 'Best internal masked validation checkpoint',
                  'limitations': f'{len(groups["train"])} training recordings; correlated frames and possibly shared locations. Candidate has no person classes or anomaly classes and is not installed in the live pipeline.'}
    (directory / 'provenance.json').write_text(json.dumps(provenance, indent=2), encoding='utf-8')
    output = report_root / 'candidate.json'
    candidate = evaluate(manifest_path, output, best, calibrate=expanded)
    baseline_val, candidate_val = baseline['splits']['val'], candidate['splits']['val']
    comparison = {'created_at_utc': datetime.now(timezone.utc).isoformat(),
                  'manifest_sha256': sha256_file(manifest_path), 'baseline': baseline_val,
                  'candidate': candidate_val, 'checkpoint': str(best),
                  'delta': {key: candidate_val[key] - baseline_val[key] for key in ('precision', 'recall', 'f1')},
                  'training_performed': True, 'live_models_modified': False, 'official_test_used': False,
                  'decision': 'Offline candidate only; more recordings and person/vehicle regression checks required before adoption.'}
    if expanded:
        calibrated = {name: report['calibration']['splits']['val'] for name, report in [('baseline', baseline), ('candidate', candidate)]}
        comparison['training_calibrated'] = {
            **calibrated, 'baseline_confidence': baseline['calibration']['selected_confidence'],
            'candidate_confidence': candidate['calibration']['selected_confidence'],
            'selection_split': 'train', 'validation_used_for_selection': False,
            'delta': {key: calibrated['candidate'][key] - calibrated['baseline'][key] for key in ('precision', 'recall', 'f1')},
        }
    (report_root / 'comparison.json').write_text(json.dumps(comparison, indent=2), encoding='utf-8')
    print(json.dumps(comparison, indent=2), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--epochs', type=int, default=20)
    parser.add_argument('--expanded', action='store_true')
    args = parser.parse_args()
    train(args.epochs, args.expanded)


if __name__ == '__main__':
    main()
