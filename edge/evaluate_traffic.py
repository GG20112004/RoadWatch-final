"""Real saved-video object/tracker/rule replay in an isolated evidence store."""
import argparse
from datetime import datetime, timezone
import json
import math
from time import perf_counter

import cv2
import torch
from ultralytics import YOLO

from edge.prepare_detrac import write_json
from edge.scene_tracker import CLASSES, SceneTracker
from shared.alert_policy import LiveAlertGate
from shared.evaluation import ROOT, manifest_hash
from shared.incidents import sha256_file
from shared.scene_events import SceneEventRecorder
from shared.traffic_evaluation import (MODEL, MODEL_SHA256, CODE_FILES, REPORT,
                                      prepare_manifest, predictions_for, report_metrics, source_timestamps)
from shared.traffic_rules import TrafficRules, TYPES


def evaluate_clip(clip, model, device, run_root):
    path = ROOT / clip['path']
    if sha256_file(path) != clip['source_sha256']:
        raise ValueError('Video bytes differ from the registered source.')
    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        cap.release()
        raise ValueError('Video could not be opened.')
    fps, expected = cap.get(cv2.CAP_PROP_FPS), int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    if not math.isfinite(fps) or not 1 <= fps <= 240 or expected <= 0:
        cap.release()
        raise ValueError('Video needs a valid FPS and frame count.')
    try:
        original_times = source_timestamps(clip, ROOT, expected)
    except (ValueError, OSError):
        cap.release()
        raise
    stride = max(1, round(fps * .3))
    tracker, rules, gate = SceneTracker(), TrafficRules(clip['config']), LiveAlertGate()
    recorder = SceneEventRecorder(run_root, run_root / 'storage/incidents.sqlite3',
                                  'Offline: ' + clip['id'], {'objects': MODEL_SHA256},
                                  config={'traffic': rules.config, 'config_reviewed': clip['config_reviewed']},
                                  mode='offline video replay')
    frames, samples, events, alert_ids = 0, [], [], set()
    peaks, found = dict.fromkeys(TYPES), dict.fromkeys(TYPES, 0)
    crowd_usable, crowd_after_warmup, max_objects = 0, 0, 0
    started = perf_counter()
    try:
        while True:
            ok, image = cap.read()
            if not ok:
                break
            frame_number = frames
            frames += 1
            if frame_number % stride:
                continue
            if original_times is not None and frame_number >= len(original_times):
                raise ValueError('Decoded frames exceed the registered source capture clock.')
            timestamp = original_times[frame_number] if original_times is not None else frame_number / fps
            height, width = image.shape[:2]
            result = model.predict(image, device=device, classes=list(CLASSES), conf=.1, iou=.7,
                                   imgsz=640, max_det=100, verbose=False, save=False,
                                   save_txt=False, save_crop=False, show=False)[0]
            objects = tracker.update(result.boxes, timestamp, (width, height))
            candidates, report = rules.update(timestamp, objects, (width, height))
            alerts = gate.update(timestamp, clip['id'], None, None, candidates)
            alert_ids.update(a['id'] for a in alerts)
            for candidate in candidates:
                found[candidate['kind']] += 1
                event = recorder.save(candidate, datetime.now(timezone.utc).isoformat(), (width, height))
                if sha256_file(run_root / event['evidence']['path']) != event['evidence']['sha256']:
                    raise ValueError('Offline derived evidence hash mismatch.')
                events.append({'kind': candidate['kind'], 'track_id': candidate['track_id'],
                               'start': candidate['start'], 'confirmed_at': candidate['end'],
                               'reason': candidate['reason'], 'event_id': event['event_id'],
                               'evidence_path': (run_root / event['evidence']['path']).relative_to(ROOT).as_posix(),
                               'evidence_sha256': event['evidence']['sha256']})
            for kind in TYPES:
                index = report[kind]['index']
                if index is not None:
                    peaks[kind] = max(peaks[kind] if peaks[kind] is not None else index, index)
            if timestamp >= 1:
                crowd_after_warmup += 1
                crowd_usable += report['crowd']['index'] is not None
            max_objects = max(max_objects, len(objects))
            samples.append({'time_seconds': timestamp, 'object_count': len(objects),
                            'objects': objects,
                            'person_count': sum(o['class_name'] == 'person' for o in objects),
                            'indices': {kind: report[kind]['index'] for kind in TYPES},
                            'crowd_status': report['crowd']['status']})
            model.predictor.results = model.predictor.batch = model.predictor.dataset = None
            del result, image
    finally:
        cap.release()
    if frames != expected:
        raise ValueError(f'Incomplete decoding: {frames}/{expected} declared frames; no negative result scored.')
    if sha256_file(path) != clip['source_sha256']:
        raise ValueError('Source bytes changed during replay.')
    source_timestamps(clip, ROOT, expected)
    fraction = crowd_usable / crowd_after_warmup if crowd_after_warmup else 0.
    duration = samples[-1]['time_seconds'] if samples else 0.
    predictions, reasons = predictions_for(clip, duration, len(samples), found, fraction)
    return {'id': clip['id'], 'split': clip['split'], 'source_group': clip['source_group'],
            'labels': clip['labels'], 'status': 'complete', 'predictions': predictions,
            'prediction_reasons': reasons, 'config_reviewed': clip['config_reviewed'],
            'candidate_counts': found, 'peak_indices': peaks, 'usable_crowd_fraction_after_warmup': fraction,
            'decoded_frames': frames, 'sampled_frames': len(samples), 'source_fps': fps,
            'time_basis': 'Original source capture timestamps' if original_times is not None else 'Source frame number / declared FPS',
            'source_clock_sha256': clip.get('source_clock_sha256'),
            'sampling_stride': stride, 'sampling_interval_seconds': stride / fps,
            'last_sample_seconds': duration, 'maximum_tracked_objects': max_objects,
            'alarm_messages': len(alert_ids), 'events': events, 'samples': samples,
            'offline_processing_seconds': perf_counter() - started}


def evaluate():
    manifest = prepare_manifest()
    if sha256_file(ROOT / MODEL) != MODEL_SHA256:
        raise ValueError('Active object model differs from the pinned baseline; review provenance first.')
    model = YOLO(str(ROOT / MODEL))
    if any(model.names.get(label) != category for label, category in CLASSES.items()):
        raise ValueError('Replay needs the original multi-class people/vehicle detector.')
    device = 0 if torch.cuda.is_available() else 'cpu'
    run_root = ROOT / 'storage/traffic_video_checks' / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    rows = []
    for clip in manifest['clips']:
        print('Replaying actual video: ' + clip['id'], flush=True)
        try:
            row = evaluate_clip(clip, model, device, run_root)
        except (ValueError, OSError, RuntimeError) as error:
            row = {'id': clip['id'], 'split': clip['split'], 'source_group': clip['source_group'],
                   'labels': clip['labels'], 'status': 'failed', 'predictions': dict.fromkeys(TYPES), 'error': str(error)}
        rows.append(row)
        print(json.dumps({key: row.get(key) for key in ('id', 'status', 'sampled_frames', 'candidate_counts', 'predictions', 'error')}), flush=True)
    if sha256_file(ROOT / MODEL) != MODEL_SHA256:
        raise ValueError('Model weights changed during replay.')
    report = {'test': 'Real saved-video object/tracker/rule replay; unknown labels and draft areas excluded from scoring',
              'run_at_utc': datetime.now(timezone.utc).isoformat(), 'manifest_sha256': manifest_hash(manifest),
              'model_sha256': MODEL_SHA256, 'code_sha256': {name: sha256_file(ROOT / name) for name in CODE_FILES},
              'device': torch.cuda.get_device_name(0) if device == 0 else 'CPU',
              'parameters': {'object_confidence': .1, 'nms_iou': .7, 'image_size': 640, 'max_detections': 100,
                             'target_sampling_seconds': .3, 'tracker': 'Existing class-separated SceneTracker'},
              'clips': rows, 'metrics': report_metrics(rows),
              'isolated_check_directory': run_root.relative_to(ROOT).as_posix(),
              'production_database_modified': False, 'live_models_modified': False,
              'camera_settings_modified': False, 'training_performed': False,
              'browser_sound_played': False, 'external_alerts': 'disabled',
              'limitations': ['No known highway/crowd labels are inferred from earlier accident/fight labels.',
                              'Draft areas/direction produce exploratory candidates, not scored positives or negatives.',
                              'Crowd index is an unvalidated heuristic, not stampede probability or physical density.',
                              'Clip presence does not measure onset timing, localisation or mechanical breakdown.',
                              'Source-time replay does not test webcam capture, browser audibility or real-time load.',
                              'Incomplete decoding, short clips, disabled rules and insufficient crowd data are excluded.',
                              'Starter videos are development examples; more independent positives/negatives are needed.']}
    write_json(run_root / 'report.json', report)
    write_json(REPORT, report)
    print('Saved report: ' + str(REPORT), flush=True)
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--prepare-only', action='store_true')
    args = parser.parse_args()
    if args.prepare_only:
        prepare_manifest()
    else:
        report = evaluate()
        if any(row['status'] != 'complete' for row in report['clips']):
            raise SystemExit('One or more videos failed; details are saved in the report.')
