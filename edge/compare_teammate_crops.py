"""Paired offline full-frame/crop pose experiment on bounded development intervals."""
from collections import Counter
from datetime import datetime, timezone
import gzip
import json
import math
from time import perf_counter

import cv2
import numpy as np
import torch
from ultralytics import YOLO

from edge.compare_teammate_cadence import explain_pose_matches, history_resets
from edge.evaluate_teammate_videos import model_hashes
from edge.prepare_detrac import write_json
from edge.scene_tracker import SceneTracker, CLASSES
from edge.teammate_human_monitor import HumanPoseWindow, MoveNetClient, match_movenet_people
from edge.teammate_pose_model import TeammatePoseModel
from shared.evaluation import ROOT, load_manifest, manifest_hash
from shared.incidents import sha256_file
from shared.person_pose_crop import person_crop_rectangle, project_crop_result, reject_duplicate_crop_poses
from shared.teammate_evaluation import human_clip_prediction

OUTPUT = ROOT/'storage/teammate_evaluation/crop-comparison.json'
CODE = ('edge/compare_teammate_crops.py', 'shared/person_pose_crop.py', 'edge/compare_teammate_cadence.py',
        'edge/scene_tracker.py', 'edge/live_monitor.py', 'edge/teammate_human_monitor.py',
        'edge/teammate_pose_model.py', 'scripts/teammate_movenet_worker.py',
        'shared/scene_rules.py', 'shared/teammate_evaluation.py')
PLANS = ({'id': 'walking-full', 'clip_id': 'walking-review', 'start': 0., 'end': None},
         {'id': 'restaurant-205.5-216', 'clip_id': 'fight-demo-review', 'start': 205.5, 'end': 216.})
MAX_CROPS = 6


def crop_matches(frame, objects, extractor):
    height, width = frame.shape[:2]
    people = sorted([obj for obj in objects if obj['class_name'] == 'person'],
                    key=lambda obj: (-obj['score'], obj['track_id']))
    matched, reasons, cache = {}, Counter(), []
    reasons['skipped_capacity'] = max(0, len(people)-MAX_CROPS)
    for target in people[:MAX_CROPS]:
        rectangle = person_crop_rectangle(target['box'], (width, height))
        if rectangle is None:
            reasons['too_small_for_crop'] += 1
            continue
        x0, y0, x1, y1 = rectangle
        reasons['crop_requests'] += 1
        image = np.ascontiguousarray(frame[y0:y1, x0:x1])
        result = extractor.infer(image)
        del image
        projected = project_crop_result(result, rectangle, (width, height))
        proposed = match_movenet_people(projected, objects)
        reasons.update(explain_pose_matches(projected, objects, proposed))
        key = target['track_id']
        if key in proposed:
            matched[key] = proposed[key]
            reasons['accepted_target_before_duplicate_guard'] += 1
        else:
            reasons['target_without_accepted_pose'] += 1
        # Numeric output only; neither original images nor crop pixels are saved.
        cache.append({'target_track_id': key, 'crop_rectangle': rectangle, 'projected_result': projected})
    matched, duplicate_ids = reject_duplicate_crop_poses(matched)
    reasons['near_identical_pose_ids_rejected'] = len(duplicate_ids)
    reasons['accepted_unique_target_observations'] = len(matched)
    return matched, {key: value for key, value in reasons.items() if value}, cache


def interval_bounds(plan, fps, expected):
    if not math.isfinite(fps) or not 1 <= fps <= 240 or expected <= 0:
        raise ValueError('Valid source cadence and frame count required.')
    first = round(plan['start']*fps)
    last = expected if plan['end'] is None else round(plan['end']*fps)
    if not 0 <= first < last <= expected:
        raise ValueError('The complete planned interval must fit within the source.')
    return first, last


def summarize(plan, clip, samples, candidates, gate_counts, resets, decoded, fps, bounds):
    people = [p for s in samples for p in s['people']]
    scored = [p for p in people if p.get('scores')]
    return {'interval_id': plan['id'], 'clip_id': clip['id'], 'source_group': clip['source_group'],
            'source_sha256': clip['source_sha256'], 'status': 'complete',
            'first_frame': bounds[0], 'end_frame_exclusive': bounds[1], 'decoded_interval_frames': decoded,
            'source_fps': fps, 'sampling_fps': fps/3, 'sampled_frames': len(samples),
            'fight_reference': clip['labels']['fight'] if plan['end'] is None else None,
            'fall_reference': None,
            'maximum_reliable_pose_run': max((p['frames'] for p in people), default=0),
            'scored_person_windows': len(scored),
            'accepted_person_observations': sum(p['frames'] > 0 for p in people),
            'tracked_person_observations': len(people),
            'top_class_window_counts': dict(Counter(max(p['scores'], key=p['scores'].get) for p in scored)),
            'maximum_class_scores': {kind: max((p['scores'][kind] for p in scored), default=None)
                                     for kind in ('normal', 'fighting', 'fall')},
            'candidate_counts': {kind: sum(c['kind'] == kind for c in candidates) for kind in ('fight', 'fall')},
            'predictions': {kind: human_clip_prediction(samples, candidates, kind) for kind in ('fight', 'fall')},
            'pose_gate_counts': dict(gate_counts), 'history_reset_counts': dict(resets),
            'samples': samples, 'candidates': candidates}


def replay_interval(plan, clip, detector, extractor, classifier, device):
    path = ROOT/clip['path']
    if sha256_file(path) != clip['source_sha256']:
        raise ValueError('Source fingerprint differs.')
    capture = cv2.VideoCapture(str(path))
    tracker = SceneTracker()
    modes = ('full-frame', 'person-crops')
    windows = {mode: HumanPoseWindow() for mode in modes}
    samples = {mode: [] for mode in modes}
    candidates = {mode: [] for mode in modes}
    gates = {mode: Counter() for mode in modes}
    resets = {mode: Counter() for mode in modes}
    cache = []
    decoded, started = 0, perf_counter()
    try:
        fps = capture.get(cv2.CAP_PROP_FPS)
        expected = int(capture.get(cv2.CAP_PROP_FRAME_COUNT))
        if not capture.isOpened():
            raise ValueError('Source cannot be opened.')
        first, last = interval_bounds(plan, fps, expected)
        if first and (not capture.set(cv2.CAP_PROP_POS_FRAMES, first) or
                      abs(capture.get(cv2.CAP_PROP_POS_FRAMES)-first) > .5):
            raise ValueError('Could not seek to the exact planned start frame.')
        for number in range(first, last):
            ok, frame = capture.read()
            if not ok or abs(capture.get(cv2.CAP_PROP_POS_FRAMES)-(number+1)) > .5:
                raise ValueError('Interval decoding stopped or frame position differs.')
            decoded += 1
            if (number-first) % 3:
                continue
            height, width = frame.shape[:2]
            timestamp = number/fps+.001
            detection = detector.predict(frame, device=device, classes=list(CLASSES), conf=.1, max_det=100,
                                         verbose=False, save=False, show=False, save_txt=False, save_crop=False)[0]
            objects = tracker.update(detection.boxes, timestamp, (width, height))
            detector.predictor.results = detector.predictor.batch = detector.predictor.dataset = None
            del detection
            raw = extractor.infer(frame)
            full_matched = match_movenet_people(raw, objects)
            full_gates = explain_pose_matches(raw, objects, full_matched)
            cropped, crop_gates, crop_cache = crop_matches(frame, objects, extractor)
            for mode, matched, reasons in (('full-frame', full_matched, full_gates),
                                          ('person-crops', cropped, crop_gates)):
                lost = history_resets(windows[mode], timestamp, matched, objects)
                new_candidates, report = windows[mode].update(timestamp, matched, objects, classifier)
                samples[mode].append({'source_frame': number, 'time_seconds': number/fps,
                                      'people': report['people'], 'history_reset_counts': lost})
                candidates[mode].extend({key: c[key] for key in ('kind', 'track_id', 'start', 'end', 'model_score', 'class_scores')}
                                        for c in new_candidates)
                gates[mode].update(reasons)
                resets[mode].update(lost)
            cache.append({'source_frame': number, 'time_seconds': number/fps, 'objects': objects,
                          'full_frame_result': raw, 'crop_results': crop_cache})
            if len(cache) % 50 == 0:
                print(f"  {plan['id']}: {len(cache)} paired observations, source {number/fps:.1f}s", flush=True)
            del frame
        if decoded != last-first or sha256_file(path) != clip['source_sha256']:
            raise ValueError('Source changed or planned interval is incomplete.')
    finally:
        capture.release()
    rows = []
    for mode in modes:
        row = summarize(plan, clip, samples[mode], candidates[mode], gates[mode], resets[mode], decoded, fps, (first, last))
        row['variant'] = mode
        rows.append(row)
        print(json.dumps({k: row[k] for k in ('interval_id', 'variant', 'scored_person_windows',
                         'maximum_reliable_pose_run', 'maximum_class_scores', 'top_class_window_counts', 'candidate_counts')}), flush=True)
    return rows, {'interval_id': plan['id'], 'source_sha256': clip['source_sha256'], 'samples': cache,
                  'paired_processing_seconds': perf_counter()-started, 'backend': raw['backend']}


def compare():
    # Bound this offline process's tiny CPU pose-classifier workload; worker threads are isolated.
    torch.set_num_threads(2)
    manifest = load_manifest()
    initial_manifest = manifest_hash(manifest)
    initial_models = model_hashes()
    initial_code = {p: sha256_file(ROOT/p) for p in CODE}
    parent = ROOT/'storage/teammate_evaluation/cadence-comparison.json'
    parent_sha = sha256_file(parent)
    previous = json.loads(parent.read_text(encoding='utf-8'))
    if (previous['manifest_sha256'] != initial_manifest or previous['model_file_hashes'] != initial_models or
            any(sha256_file(ROOT/p) != digest for p, digest in previous['code_sha256'].items())):
        raise ValueError('The original cadence comparison must be current.')
    detector = YOLO(str(ROOT/'artifacts/models/road_objects_yolov8n.pt'))
    if any(detector.names.get(key) != value for key, value in CLASSES.items()):
        raise ValueError('Unexpected object classes.')
    classifier = TeammatePoseModel()
    extractor = MoveNetClient()
    device = 0 if torch.cuda.is_available() else 'cpu'
    rows, caches = [], []
    try:
        for plan in PLANS:
            clip = next(c for c in manifest['clips'] if c['id'] == plan['clip_id'])
            print('Paired crop check: '+plan['id'], flush=True)
            current, cache = replay_interval(plan, clip, detector, extractor, classifier, device)
            rows.extend(current)
            caches.append(cache)
    finally:
        extractor.close()
    if (manifest_hash(load_manifest()) != initial_manifest or model_hashes() != initial_models or
            sha256_file(parent) != parent_sha or
            any(sha256_file(ROOT/p) != digest for p, digest in initial_code.items())):
        raise ValueError('Experiment inputs/code changed; comparison is invalid.')
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    cache_path = ROOT/f'storage/teammate_evaluation/crop-runs/{stamp}/numeric-poses.json.gz'
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache_path.write_bytes(gzip.compress(json.dumps({'schema_version': 1, 'intervals': caches}, allow_nan=False).encode('utf-8'), mtime=0))
    result = {'test': 'Paired full-frame/person-crop pose development experiment; bounded source intervals',
              'run_at_utc': datetime.now(timezone.utc).isoformat(), 'manifest_sha256': initial_manifest,
              'parent_cadence_sha256': parent_sha, 'model_file_hashes': initial_models, 'code_sha256': initial_code,
              'numeric_cache': {'path': cache_path.relative_to(ROOT).as_posix(), 'sha256': sha256_file(cache_path)},
              'plans': PLANS, 'rows': rows, 'processing': [{k: c[k] for k in ('interval_id', 'paired_processing_seconds', 'backend')} for c in caches],
              'policy': {'source_stride': 3, 'pose_window': 30, 'threshold': .8, 'margin': .1,
                         'confirmation_windows': 2, 'maximum_person_crops': MAX_CROPS,
                         'crop_context_per_side': .2, 'duplicate_pose_mean_joint_distance': .02,
                         'pytorch_cpu_threads': torch.get_num_threads()},
              'training_performed': False, 'live_settings_modified': False, 'production_database_modified': False,
              'camera_started': False, 'source_or_crop_images_saved': False, 'external_alerts': 'disabled',
              'limitations': ['Two reused development inputs; interval selection follows earlier inspection, not random independent evaluation.',
                              'Restaurant interval fight and all fall references are unknown; parent clip labels are not actor/time labels.',
                              'Full-frame and crop branches share the exact same detections/IDs/times; person identities are not independently verified.',
                              'Crop-specific near-identical-pose rejection is an extra ambiguity guard; it may reject distinct close people.',
                              'Cropping can improve visible detail, not recover genuinely hidden joints; no missing poses are fabricated or bridged.',
                              'Classifier scores and overlapping window counts do not establish accuracy.',
                              'Original source-square coordinates are restored before checkpoint hip/shoulder normalization.',
                              'Numeric cache contains model outputs and tracked coordinates only, never RGB images.']}
    write_json(cache_path.parent/'report.json', result)
    write_json(OUTPUT, result)
    print('Saved offline crop comparison: '+str(OUTPUT), flush=True)
    return result


if __name__ == '__main__':
    compare()
