"""Frozen vehicle detection and short-block ByteTrack test; never trains/installs."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
from time import perf_counter

import cv2
import torch
from ultralytics import YOLO
from ultralytics.engine.results import Boxes

from edge.prepare_detrac_holdout import DATA, freeze_protocol
from edge.prepare_detrac import write_json
from edge.scene_tracker import SceneTracker
from shared.detrac_data import COCO_VEHICLES, read_sequence, frame_labels, score_frame, summarize
from shared.detrac_holdout import TrackContinuity, validate_holdout_manifest
from shared.evaluation import ROOT
from shared.incidents import sha256_file


def checked_manifest(protocol):
    if sha256_file(ROOT / protocol['development_manifest']) != protocol['development_manifest_sha256']:
        raise ValueError('Development data changed since the held-out policy was frozen.')
    manifest = json.loads((DATA / 'manifest.json').read_text(encoding='utf-8'))
    if manifest['protocol_sha256'] != sha256_file(DATA / 'protocol.json'):
        raise ValueError('Held-out manifest refers to a different frozen policy.')
    development = json.loads((ROOT / protocol['development_manifest']).read_text(encoding='utf-8'))
    validate_holdout_manifest(manifest, development, protocol['parameters'])
    annotations = {}
    for sequence in manifest['sequences']:
        path = DATA / f'raw/annotations/{sequence}.xml'
        if sha256_file(path) != manifest['annotation_sha256'][sequence]:
            raise ValueError('Test annotations differ from their recorded hash.')
        annotations[sequence] = read_sequence(path, sequence)
    for row in manifest['frames']:
        expected = f'data/detrac-holdout/raw/images/{row["sequence"]}/img{row["frame"]:05d}.jpg'
        if row['path'] != expected or (row['width'], row['height']) != (960, 540):
            raise ValueError('Unexpected held-out image location or shape.')
        targets, ignored = frame_labels(annotations[row['sequence']], row['frame'], 960, 540)
        if row['targets'] != targets or row['ignored_regions'] != ignored:
            raise ValueError('Held-out numeric labels differ from original XML.')
    return manifest


def track_summary(rows, continuity):
    result = summarize(rows)
    entries = [counter.summary() for counter in continuity.values()]
    for key in ('adjacent_matched_pairs', 'same_id_pairs', 'adjacent_id_changes', 'visible_missing_returns'):
        result[key] = sum(entry[key] for entry in entries)
    result['adjacent_pair_stability'] = result['same_id_pairs'] / result['adjacent_matched_pairs'] if result['adjacent_matched_pairs'] else None
    return result


def check_tracker_parameters(tracker, parameters):
    tracker.reset()
    for implementation in tracker.trackers.values():
        settings = implementation.args
        for field, expected in [('track_high_thresh', parameters['tracker_high_threshold']),
                                ('track_low_thresh', parameters['tracker_low_threshold']),
                                ('new_track_thresh', parameters['tracker_new_threshold']),
                                ('track_buffer', parameters['tracker_buffer']),
                                ('match_thresh', parameters['tracker_match_threshold']),
                                ('fuse_score', parameters['tracker_fuse_score'])]:
            if getattr(settings, field) != expected:
                raise ValueError('Live tracker parameters differ from the frozen test policy.')


def measure(name, specification, protocol, manifest):
    path = ROOT / specification['path']
    if sha256_file(path) != specification['sha256']:
        raise ValueError('Model checksum differs from the frozen held-out model.')
    device = 0 if torch.cuda.is_available() else 'cpu'
    model = YOLO(str(path))
    candidate = name == 'candidate'
    if candidate and model.names != {0: 'vehicle'}:
        raise ValueError('Frozen candidate taxonomy is no longer the single vehicle class.')
    parameters = protocol['parameters']
    trackers = {seq: SceneTracker() for seq in manifest['sequences']}
    for tracker in trackers.values():
        check_tracker_parameters(tracker, parameters)
    continuity = {seq: TrackContinuity() for seq in manifest['sequences']}
    detection_rows, tracking_rows, inference_seconds = [], [], 0.
    started = perf_counter()
    for index, row in enumerate(manifest['frames'], 1):
        image_path = ROOT / row['path']
        if sha256_file(image_path) != row['sha256']:
            raise ValueError('Held-out source image differs from the manifest.')
        image = cv2.imread(str(image_path))
        if image is None or image.shape != (row['height'], row['width'], 3):
            raise ValueError('Held-out source image cannot be decoded at its recorded shape.')
        before = perf_counter()
        result = model.predict(image, device=device, classes=[0] if candidate else COCO_VEHICLES,
                               conf=parameters['prediction_floor'], iou=parameters['nms_iou'],
                               imgsz=parameters['input_size'], max_det=parameters['max_detections'],
                               verbose=False, save=False, save_txt=False, save_crop=False, show=False)[0]
        numeric = result.boxes.data.cpu()
        inference_seconds += perf_counter() - before
        if row['detection']:
            predictions = [{'box': box[:4].tolist(), 'score': float(box[4])}
                           for box in numeric if float(box[4]) >= specification['detection_confidence']]
            scored = score_frame(row['targets'], predictions, row['ignored_regions'])
            scored.pop('pairs')
            detection_rows.append({'sequence': row['sequence'], 'frame': row['frame'], **scored})
        if row['tracking']:
            detections = numeric.clone()
            if candidate:
                # Offline generic-vehicle association uses one internal slot.
                # This does NOT relabel live detections as cars or replace people.
                detections[:, 5] = 2
            objects = trackers[row['sequence']].update(
                Boxes(detections, (row['height'], row['width'])),
                row['frame'] / parameters['nominal_source_fps'], (row['width'], row['height']))
            predictions = [{'box': [obj['box'][0] * row['width'], obj['box'][1] * row['height'],
                                    obj['box'][2] * row['width'], obj['box'][3] * row['height']],
                            'score': obj['score'], 'track_id': obj['track_id']} for obj in objects]
            scored = score_frame(row['targets'], predictions, row['ignored_regions'])
            matches = {pair['track_id']: pair['prediction']['track_id'] for pair in scored.pop('pairs')}
            continuity[row['sequence']].update(row['frame'], [target['track_id'] for target in row['targets']],
                                               matches, parameters['tracking_source_frame_stride'])
            tracking_rows.append({'sequence': row['sequence'], 'frame': row['frame'],
                                  'gt_track_matches': list(matches.items()), **scored})
        model.predictor.results = None
        model.predictor.batch = None
        model.predictor.dataset = None
        del result, image
        if index % 80 == 0 or index == len(manifest['frames']):
            print(f'{name}: measured {index}/{len(manifest["frames"])} unique held-out images', flush=True)
    required = {'person', 'bicycle', 'car', 'motorcycle', 'bus', 'truck'}
    return {'model_sha256': specification['sha256'], 'model_classes': model.names,
            'direct_multiclass_replacement_compatible': required <= set(model.names.values()),
            'detection_confidence': specification['detection_confidence'],
            'detection': summarize(detection_rows), 'tracking': track_summary(tracking_rows, continuity),
            'detection_by_sequence': {seq: summarize([r for r in detection_rows if r['sequence'] == seq]) for seq in manifest['sequences']},
            'tracking_by_sequence': {seq: {**summarize([r for r in tracking_rows if r['sequence'] == seq]),
                                         **continuity[seq].summary()} for seq in manifest['sequences']},
            'detection_by_weather': {weather: summarize([r for r in detection_rows if manifest['sequences'][r['sequence']] == weather])
                                     for weather in sorted(set(manifest['sequences'].values()))},
            'detection_frames': detection_rows, 'tracking_frames': tracking_rows,
            'inference_seconds': inference_seconds, 'total_seconds': perf_counter() - started,
            'device': torch.cuda.get_device_name(0) if device == 0 else 'CPU'}


def evaluate():
    protocol = freeze_protocol()
    manifest = checked_manifest(protocol)
    results = {name: measure(name, specification, protocol, manifest) for name, specification in protocol['models'].items()}
    for specification in protocol['models'].values():
        if sha256_file(ROOT / specification['path']) != specification['sha256']:
            raise ValueError('Model weights changed during offline measurement.')
    report = {'test': 'Frozen held-out vehicle sample and short-block tracking diagnostic; no training, installation or event accuracy',
              'created_at_utc': datetime.now(timezone.utc).isoformat(),
              'protocol_sha256': sha256_file(DATA / 'protocol.json'),
              'manifest_sha256': sha256_file(DATA / 'manifest.json'), 'parameters': protocol['parameters'],
              'scoring_source_sha256': sha256_file(ROOT / 'shared/detrac_data.py'),
              'tracker_source_sha256': sha256_file(ROOT / 'edge/scene_tracker.py'),
              'results': results,
              'delta_detection': {key: results['candidate']['detection'][key] - results['baseline']['detection'][key]
                                  for key in ('precision', 'recall', 'f1', 'occluded_recall')},
              'official_test_used': True, 'official_test_recordings_scored': list(manifest['sequences']),
              'remaining_official_test_recordings': 32, 'full_official_benchmark_completed': False,
              'training_performed': False, 'thresholds_retuned': False, 'live_models_modified': False,
              'production_database_modified': False, 'external_alerts': 'disabled',
              'decision': 'Keep existing live multi-class detector. Candidate is vehicle-only; held-out results and short-block associations cannot establish a safe replacement or event accuracy.',
              'limitations': ['Only eight official test recordings; sampled neighbouring frames and locations may be correlated.',
                              'Detection uses frozen training-selected thresholds (baseline 0.3, candidate 0.5). No test threshold search.',
                              'Tracking uses original live ByteTrack settings and confidence floor 0.1; baseline retains COCO class-separated states while the candidate uses one generic vehicle slot.',
                              'Track matches use score-ordered one-to-one IoU >=0.5. Adjacent matched-ID changes and visible missing returns are local diagnostics, not official ID switches, MOTA, IDF1 or tracking accuracy.',
                              'Eight 40-sample blocks span about 12.5 seconds each at 8/25-second intervals; they omit longer identities, scenes and cross-camera continuity.',
                              'Offline synthetic sample timestamps and inference timing do not test webcam capture or full live pipeline latency.',
                              'UA-DETRAC vehicle labels do not measure accidents, overlap-versus-collision, wrong-way, stalled vehicles, fighting, falls or stampede probability.',
                              'These eight test recordings are now consumed for this frozen comparison; future tuning must treat them as seen. The other 32 remain reserved.']}
    output = ROOT / 'storage/detrac-holdout/report.json'
    write_json(output, report)
    print(json.dumps({'detection': {name: value['detection'] for name, value in results.items()},
                      'tracking': {name: value['tracking'] for name, value in results.items()},
                      'training_performed': False, 'thresholds_retuned': False,
                      'live_models_modified': False, 'report': str(output)}, indent=2), flush=True)
    return report


if __name__ == '__main__':
    argparse.ArgumentParser(description=__doc__).parse_args()
    evaluate()
