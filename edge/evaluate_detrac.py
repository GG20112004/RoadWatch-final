"""Measure the existing vehicle detector on original UA-DETRAC pilot images."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
from time import perf_counter

import cv2
import torch
from ultralytics import YOLO

from shared.detrac_data import COCO_VEHICLES, score_frame, summarize
from shared.evaluation import ROOT
from shared.incidents import sha256_file

MODEL = ROOT / 'artifacts/models/road_objects_yolov8n.pt'
MODEL_SHA256 = '31e20dde3def09e2cf938c7be6fe23d9150bbbe503982af13345706515f2ef95'
CONFIDENCE_GRID = (.1, .2, .3, .4, .5, .6, .7, .8, .9)


def select_training_threshold(summaries):
    """Choose on training data only; ties prefer fewer misses (lower threshold)."""
    return max(summaries, key=lambda threshold: (
        summaries[threshold]['f1'] if summaries[threshold]['f1'] is not None else -1,
        -threshold))


def evaluate(manifest_path, output, candidate=None, calibrate=False):
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    if set(manifest['sequences'].values()) != {'train', 'val'}:
        raise ValueError('Expected separate training and validation recordings.')
    for row in manifest['frames']:
        if row['split'] != manifest['sequences'][row['sequence']]:
            raise ValueError('Sequence appears across splits.')
    if sha256_file(MODEL) != MODEL_SHA256:
        raise ValueError('Live object model differs from its pinned source; refusing a mislabeled baseline.')
    model_path = Path(candidate) if candidate else MODEL
    candidate_provenance = None
    if candidate:
        provenance_path = model_path.parent.parent / 'provenance.json'
        candidate_provenance = json.loads(provenance_path.read_text(encoding='utf-8'))
        if (candidate_provenance['manifest_sha256'] != sha256_file(manifest_path)
                or candidate_provenance['best_sha256'] != sha256_file(model_path)):
            raise ValueError('Candidate weights or dataset differ from their training provenance.')
    started = perf_counter()
    device = 0 if torch.cuda.is_available() else 'cpu'
    model = YOLO(str(model_path))
    classes = [0] if candidate else COCO_VEHICLES
    if candidate and model.names != {0: 'vehicle'}:
        raise ValueError('Candidate must use the recorded single vehicle class.')
    rows, inference_seconds = [], 0.
    threshold_rows = {threshold: [] for threshold in CONFIDENCE_GRID} if calibrate else {}
    for index, row in enumerate(manifest['frames'], start=1):
        path = ROOT / row['path']
        if sha256_file(path) != row['sha256']:
            raise ValueError('Source frame differs from its recorded fingerprint.')
        image = cv2.imread(str(path))
        if image is None or image.shape[:2] != (row['height'], row['width']):
            raise ValueError('Source frame cannot be decoded at the recorded dimensions.')
        before = perf_counter()
        result = model.predict(image, device=device, classes=classes, conf=.1, iou=.7,
                               imgsz=640, max_det=100, verbose=False, save=False,
                               save_txt=False, save_crop=False, show=False)[0]
        predictions = [{'box': box[:4].tolist(), 'score': float(box[4]),
                        'class_name': model.names[int(box[5])]} for box in result.boxes.data.cpu().numpy()]
        inference_seconds += perf_counter() - before
        scored = score_frame(row['targets'], predictions, row['ignored_regions'])
        # Numeric results only; no source-frame previews, incidents or camera capture.
        scored.pop('pairs')
        rows.append({'sequence': row['sequence'], 'frame': row['frame'], 'split': row['split'], **scored})
        for threshold, measurements in threshold_rows.items():
            counts = score_frame(row['targets'], [p for p in predictions if p['score'] >= threshold], row['ignored_regions'])
            counts.pop('pairs')
            measurements.append({'sequence': row['sequence'], 'split': row['split'], **counts})
        model.predictor.results = None
        model.predictor.batch = None
        model.predictor.dataset = None
        del image, result
        if index % 40 == 0 or index == len(manifest['frames']):
            print(f'Measured {index}/{len(manifest["frames"])} frames', flush=True)
    summaries = {split: summarize([r for r in rows if r['split'] == split]) for split in ('train', 'val')}
    report = {'test': 'Pooled vehicle detection diagnostic on a small separate-recording UA-DETRAC development pilot',
              'created_at_utc': datetime.now(timezone.utc).isoformat(),
              'manifest_sha256': sha256_file(manifest_path), 'model_sha256': sha256_file(model_path),
              'model': 'Offline single-vehicle fine-tuning candidate' if candidate else 'Existing RoadWatch YOLOv8n COCO object detector',
              'candidate_provenance': candidate_provenance, 'thresholds_changed': False,
              'parameters': {'confidence': .1, 'nms_iou': .7, 'input_size': 640, 'max_detections': 100,
                             'matching_iou': .5, 'ignored_prediction_area_fraction': .5},
              'mapping': 'Single vehicle class' if candidate else 'COCO car/motorcycle/bus/truck predictions and all annotated vehicle types pooled into one vehicle category',
              'matching': 'Score-ordered, one-to-one IoU matching; unmatched predictions with >50% union area inside ignored regions excluded; truncation >50% targets treated as ignored',
              'splits': summaries,
              'by_sequence': {seq: summarize([r for r in rows if r['sequence'] == seq]) for seq in manifest['sequences']},
              'frames': rows, 'device': torch.cuda.get_device_name(0) if device == 0 else 'CPU',
              'torch_version': torch.__version__, 'inference_seconds': inference_seconds,
              'total_seconds': perf_counter() - started, 'training_performed': False,
              'official_test_used': False, 'live_models_modified': False, 'production_database_modified': False,
              'limitations': ['Diagnostic precision/recall at IoU 0.5, not official UA-DETRAC AP/PR-MOTA.',
                              f'{len(manifest["sequences"])} original training sequences only; nearby frames correlated and camera similarity unknown.',
                              'Ground-truth vehicle detection does not establish accident, wrong-way or stalled-event accuracy.',
                              'Evenly spaced frames do not evaluate tracking continuity or real-time latency.',
                              'COCO/UA-DETRAC taxonomies differ; motorcycle predictions are included in pooled vehicle detection.']}
    if calibrate:
        training = {threshold: summarize([r for r in values if r['split'] == 'train'])
                    for threshold, values in threshold_rows.items()}
        chosen = select_training_threshold(training)
        values = threshold_rows[chosen]
        report['calibration'] = {
            'policy': 'Maximum training-recording F1 on a fixed confidence grid; ties prefer lower confidence. Development validation and official test are not used to choose the threshold.',
            'selected_confidence': chosen, 'selection_split': 'train',
            'training_grid': training, 'validation_used_for_selection': False,
            'splits': {split: summarize([r for r in values if r['split'] == split]) for split in ('train', 'val')},
            'by_weather_validation': {weather: summarize([r for r in values if r['split'] == 'val' and
                manifest['sequence_attributes'][r['sequence']].get('sence_weather') == weather])
                for weather in sorted({attrs.get('sence_weather', 'unknown') for attrs in manifest['sequence_attributes'].values()})},
            'live_threshold_changed': False,
        }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps({'splits': summaries, 'device': report['device'], 'inference_seconds': inference_seconds,
                      'training_performed': False, 'live_models_modified': False}, indent=2))
    if calibrate:
        print(json.dumps({'training_selected_confidence': chosen, 'calibrated_validation': report['calibration']['splits']['val']}, indent=2), flush=True)
    print(f'Report: {output}', flush=True)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', type=Path, default=ROOT / 'data/detrac/manifest.json')
    parser.add_argument('--output', type=Path, default=ROOT / 'storage/detrac/baseline.json')
    parser.add_argument('--candidate', type=Path, help='Offline candidate checkpoint with matching training provenance')
    parser.add_argument('--calibrate', action='store_true')
    args = parser.parse_args()
    evaluate(args.manifest, args.output, args.candidate, args.calibrate)


if __name__ == '__main__':
    main()
