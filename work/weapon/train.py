"""Train the experimental possible-weapon detector (Claude, 21 Oct 2026). Existing models are not modified.

Init: a COPY of the pinned COCO YOLOv8n (artifacts/models/road_objects_yolov8n.pt, sha checked) placed in the new run
folder; the original file is only read. Fixed settings: 40 epochs, imgsz 640, batch 16, seed 154, freeze first 10
layers (backbone), default Ultralytics augmentation, patience 15.
Epoch choice (validation only): Ultralytics best.pt = highest validation fitness (0.1*mAP50 + 0.9*mAP50-95) on Cam1.
Threshold choice (validation only, then fixed): class-agnostic 'possible weapon' box F1 at IoU >= 0.5 on Cam1 val over
confidence 0.20..0.90 step 0.05; max F1, ties -> higher confidence. Written to <run>/threshold-selection.json.
Output: artifacts/models/weapon/<UTC>/ (weights, Ultralytics results, report.json).
"""
from datetime import datetime, timezone
import hashlib
import json
import os
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / 'artifacts/models/road_objects_yolov8n.pt'
BASE_SHA = '31e20dde3def09e2cf938c7be6fe23d9150bbbe503982af13345706515f2ef95'
DATA = ROOT / 'data/training/weapon_yolo'


def sha256(path):
    with open(path, 'rb') as s:
        return hashlib.file_digest(s, 'sha256').hexdigest()


def iou(a, b):
    ix = max(0, min(a[2], b[2]) - max(a[0], b[0])); iy = max(0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = ix * iy
    return inter / ((a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter + 1e-9)


def threshold_on_val(model, run):
    images = sorted((DATA / 'images/val').glob('*.jpg'))
    preds, truths = [], []
    for img in images:
        r = model.predict(str(img), conf=.2, verbose=False, imgsz=640)[0]
        w, h = r.orig_shape[1], r.orig_shape[0]
        preds.append([(b, float(c)) for b, c in zip(r.boxes.xyxy.cpu().tolist(), r.boxes.conf.cpu().tolist())])
        gt = []
        for line in (DATA / 'labels/val' / f'{img.stem}.txt').read_text().split('\n'):
            if line.strip():
                _, x, y, bw, bh = map(float, line.split())
                gt.append(((x - bw / 2) * w, (y - bh / 2) * h, (x + bw / 2) * w, (y + bh / 2) * h))
        truths.append(gt)
    grid = []
    for t in [round(.2 + .05 * i, 2) for i in range(15)]:
        tp = fp = fn = 0
        for p, gt in zip(preds, truths):
            kept = sorted([b for b, c in p if c >= t], key=lambda b: 0)
            used = set()
            for b in kept:
                m = max(range(len(gt)), key=lambda i: iou(b, gt[i]), default=None)
                if m is not None and m not in used and iou(b, gt[m]) >= .5:
                    tp += 1; used.add(m)
                else:
                    fp += 1
            fn += len(gt) - len(used)
        grid.append({'threshold': t, 'tp': tp, 'fp': fp, 'fn': fn,
                     'precision': tp / (tp + fp) if tp + fp else 0., 'recall': tp / (tp + fn) if tp + fn else 0.,
                     'f1': 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else 0.,
                     'images_with_any_box': sum(any(c >= t for _, c in p) for p in preds),
                     'empty_images_with_any_box': sum(any(c >= t for _, c in p) for p, g in zip(preds, truths) if not g)})
    best = max(grid, key=lambda r: (round(r['f1'], 6), r['threshold']))
    sel = {'rule': 'class-agnostic box F1 at IoU>=0.5 on Cam1 val; grid 0.20..0.90; max F1, ties -> higher confidence',
           'val_images': len(images), 'val_empty_images': sum(not g for g in truths), 'grid': grid,
           'selected_threshold': best['threshold'], 'selected': best, 'checkpoint_sha256': sha256(run / 'weights/best.pt'),
           'test_data_read': False}
    (run / 'threshold-selection.json').write_text(json.dumps(sel, indent=2), encoding='utf-8')
    return sel


def main():
    if sha256(BASE) != BASE_SHA:
        raise SystemExit('Base YOLOv8n changed; refusing.')
    os.environ['YOLO_CONFIG_DIR'] = str(ROOT / '.ultralytics')
    from ultralytics import YOLO
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    out = ROOT / 'artifacts/models/weapon'
    work = out / f'{stamp}-init'; work.mkdir(parents=True)
    init = work / 'coco_yolov8n_init.pt'; shutil.copy2(BASE, init)
    model = YOLO(str(init))
    model.train(data=str(DATA / 'data.yaml'), epochs=40, imgsz=640, batch=16, seed=154, deterministic=True, freeze=10,
                patience=15, project=str(out), name=stamp, exist_ok=False, workers=0, verbose=False, plots=True)
    run = out / stamp
    best = YOLO(str(run / 'weights/best.pt'))
    metrics = best.val(data=str(DATA / 'data.yaml'), imgsz=640, split='val', verbose=False, plots=False, project=str(run), name='val_best')
    per_class = {name: {'mAP50': float(metrics.box.ap50[i]), 'mAP50_95': float(metrics.box.ap[i])}
                 for i, name in enumerate(['handgun', 'knife']) if i < len(metrics.box.ap50)}
    sel = threshold_on_val(best, run)
    report = {'status': 'EXPERIMENTAL possible-weapon detector; offline only; never raises alarms', 'run': run.relative_to(ROOT).as_posix(),
              'base': {'path': BASE.relative_to(ROOT).as_posix(), 'sha256': BASE_SHA, 'copied_to': init.relative_to(ROOT).as_posix()},
              'data': DATA.relative_to(ROOT).as_posix(), 'classes': ['handgun', 'knife'], 'display_label': 'possible weapon',
              'settings': {'epochs': 40, 'imgsz': 640, 'batch': 16, 'seed': 154, 'freeze': 10, 'patience': 15},
              'epoch_rule': 'Ultralytics best.pt (max validation fitness on Cam1)',
              'validation_best': {'mAP50': float(metrics.box.map50), 'mAP50_95': float(metrics.box.map), 'per_class': per_class},
              'threshold': sel['selected_threshold'], 'threshold_validation': sel['selected'],
              'checkpoint_sha256': sel['checkpoint_sha256'],
              'limits': 'Three staged indoor/entrance university cameras; validation is one held-out camera with 12 knife boxes. '
                        'No frozen test. A box does not mean a person holds a weapon or intends harm.'}
    (run / 'report.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps({k: report[k] for k in ('run', 'validation_best', 'threshold', 'threshold_validation')}, indent=2))


if __name__ == '__main__':
    main()
