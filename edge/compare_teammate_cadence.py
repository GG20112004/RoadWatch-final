"""Offline sampling comparison; observe the existing human policy without changing it."""
from collections import Counter
from datetime import datetime, timezone
import json
import math
from time import perf_counter

import cv2
import numpy as np

from edge.evaluate_teammate_videos import CLIPS, CODE as EVALUATION_CODE, model_hashes
from edge.live_monitor import LiveModels, TemporalWindow
from edge.prepare_detrac import write_json
from edge.teammate_human_monitor import TeammateHumanEngine, match_movenet_people
from shared.evaluation import ROOT, load_manifest, manifest_hash
from shared.incidents import sha256_file
from shared.scene_rules import box_iou
from shared.teammate_evaluation import human_clip_prediction

OUTPUT = ROOT/'storage/teammate_evaluation/cadence-comparison.json'
TRAINING_CODE = ('third_party/teammate-hads/src/training/extract_poses.py',
                 'third_party/teammate-hads/src/training/prepare_sequences.py')
CODE = (*EVALUATION_CODE, 'edge/compare_teammate_cadence.py', *TRAINING_CODE)


def sampling_stride(source_fps, variant):
    if not math.isfinite(source_fps) or not 1 <= source_fps <= 240:
        raise ValueError('A valid source frame rate is required.')
    if variant == 'current-3.2fps':
        return max(1, round(source_fps/3.2))
    if variant == 'script-default-stride3':
        return 3
    raise ValueError('Unknown sampling experiment.')


def explain_pose_matches(result, objects, matched):
    """First failed gate per MoveNet row; verify the explanation against the real matcher."""
    transform = result['transform']
    width, height = transform['resized_width'], transform['resized_height']
    if width <= 0 or height <= 0:
        raise ValueError('Invalid MoveNet transform.')
    people = [obj for obj in objects if obj['class_name'] == 'person']
    rows = []
    for raw_row in result['people']:
        row = np.asarray(raw_row, dtype=np.float32)
        key = None
        if row.shape != (56,) or not np.isfinite(row).all():
            reason = 'invalid_numeric_pose'
        else:
            confidence = row[:51].reshape(17, 3)[:, 2]
            if row[55] < .25:
                reason = 'low_person_score'
            elif confidence.mean() < .35:
                reason = 'low_mean_joint_confidence'
            elif (confidence[5:] >= .3).sum() < 8:
                reason = 'too_few_reliable_body_joints'
            elif (confidence[[5, 6, 11, 12]] < .3).any():
                reason = 'missing_reliable_shoulder_or_hip'
            else:
                y1, x1, y2, x2 = row[51:55]
                box = np.clip([(x1*256-transform['left'])/width,
                               (y1*256-transform['top'])/height,
                               (x2*256-transform['left'])/width,
                               (y2*256-transform['top'])/height], 0, 1).tolist()
                ranked = sorted([(box_iou(box, obj['box']), obj) for obj in people],
                                key=lambda item: item[0], reverse=True)
                if not ranked or ranked[0][0] < .3:
                    reason = 'no_tracked_person_box_match'
                elif len(ranked) > 1 and ranked[0][0]-ranked[1][0] < .1:
                    reason = 'ambiguous_person_box_match'
                else:
                    reason = 'proposed'
                    key = ranked[0][1]['track_id']
        rows.append({'reason': reason, 'track_id': key})
    counts = Counter(row['track_id'] for row in rows if row['reason'] == 'proposed')
    for row in rows:
        if row['reason'] == 'proposed':
            row['reason'] = 'accepted' if counts[row['track_id']] == 1 else 'competing_poses_for_track'
    explained = {row['track_id'] for row in rows if row['reason'] == 'accepted'}
    if explained != set(matched):
        raise ValueError('Offline diagnostic no longer agrees with the unchanged pose matcher.')
    return dict(Counter(row['reason'] for row in rows))


def history_resets(window, timestamp, matched, objects):
    """Count resets of nonempty histories, rather than every unscored person row."""
    active = {key: state for key, state in window.tracks.items() if state['samples']}
    if window.last_time is not None and timestamp-window.last_time > .7:
        return {'sampling_gap': len(active)} if active else {}
    present = {obj['track_id'] for obj in objects if obj['class_name'] == 'person'}
    reasons = Counter()
    for key in active:
        if key not in matched:
            reasons['pose_rejected_on_present_track' if key in present else 'track_not_returned'] += 1
    return dict(reasons)


class DiagnosticHumanEngine(TeammateHumanEngine):
    def infer(self, frame, objects, timestamp, window):
        result = self.extractor.infer(frame)
        matched = match_movenet_people(result, objects)
        rejected = explain_pose_matches(result, objects, matched)
        resets = history_resets(window, timestamp, matched, objects)
        candidates, report = window.update(timestamp, matched, objects, self.classifier)
        report.update(pose_inference_ms=result['inference_ms'], backend=result.get('backend', 'CPU'),
                      pose_gate_counts=rejected, history_reset_counts=resets)
        return candidates, report


def replay(clip, models, variant):
    path = ROOT/clip['path']
    if sha256_file(path) != clip['source_sha256']:
        raise ValueError('Source video fingerprint differs.')
    capture = cv2.VideoCapture(str(path))
    window = TemporalWindow()
    window.teammate_enabled = True
    frames, samples, candidates = 0, [], []
    gate_counts, reset_counts = Counter(), Counter()
    started = perf_counter()
    try:
        fps = capture.get(cv2.CAP_PROP_FPS)
        expected = int(capture.get(cv2.CAP_PROP_FRAME_COUNT))
        if not capture.isOpened() or expected <= 0:
            raise ValueError('A readable, complete source video is required.')
        stride = sampling_stride(fps, variant)
        while True:
            ok, image = capture.read()
            if not ok:
                break
            number = frames
            frames += 1
            if number % stride:
                continue
            timestamp = number/fps
            models.infer(image, window, timestamp+.001)
            if window.human_failed:
                raise RuntimeError(window.human_report['status'])
            report = window.human_report
            gate_counts.update(report['pose_gate_counts'])
            reset_counts.update(report['history_reset_counts'])
            samples.append({'time_seconds': timestamp, 'people': report['people'],
                            'pose_gate_counts': report['pose_gate_counts'],
                            'history_reset_counts': report['history_reset_counts']})
            candidates.extend({key: c[key] for key in ('kind', 'track_id', 'start', 'end', 'model_score', 'class_scores')}
                              for c in window.human_candidates)
            if len(samples) % 300 == 0:
                print(f'  {variant}: {len(samples)} samples, video {timestamp:.1f}s', flush=True)
            del image
        if frames != expected or sha256_file(path) != clip['source_sha256']:
            raise ValueError('Incomplete decoding or changed source; experiment is invalid.')
    finally:
        capture.release()
    people = [p for s in samples for p in s['people']]
    scored = [p for p in people if p.get('scores')]
    return {'id': clip['id'], 'variant': variant, 'source_group': clip['source_group'],
            'source_sha256': clip['source_sha256'], 'status': 'complete',
            'fight_reference': clip['labels']['fight'], 'fall_reference': None,
            'decoded_frames': frames, 'sampled_frames': len(samples), 'source_fps': fps,
            'source_stride': stride, 'sampling_fps': fps/stride,
            'maximum_reliable_pose_run': max((p['frames'] for p in people), default=0),
            'scored_person_windows': len(scored),
            'maximum_class_scores': {kind: max((p['scores'][kind] for p in scored), default=None)
                                     for kind in ('normal', 'fighting', 'fall')},
            'scored_window_duration_range': [min(p['window_seconds'] for p in scored),
                                            max(p['window_seconds'] for p in scored)] if scored else None,
            'candidate_counts': {kind: sum(c['kind'] == kind for c in candidates) for kind in ('fight', 'fall')},
            'predictions': {kind: human_clip_prediction(samples, candidates, kind) for kind in ('fight', 'fall')},
            'pose_gate_counts': dict(gate_counts), 'history_reset_counts': dict(reset_counts),
            'backend': report['backend'], 'processing_seconds': perf_counter()-started,
            'samples': samples, 'candidates': candidates}


def compare():
    manifest = load_manifest()
    initial_manifest = manifest_hash(manifest)
    initial_models = model_hashes()
    initial_code = {p: sha256_file(ROOT/p) for p in CODE}
    baseline_path = ROOT/'storage/teammate_evaluation/latest.json'
    baseline_sha = sha256_file(baseline_path)
    baseline = json.loads(baseline_path.read_text(encoding='utf-8'))
    if (baseline['manifest_sha256'] != initial_manifest or baseline['model_file_hashes'] != initial_models or
            any(sha256_file(ROOT/p) != digest for p, digest in baseline['code_sha256'].items())):
        raise ValueError('Run the original evaluation first; its references must still be current.')
    selected = [c for c in manifest['clips'] if c['id'] in CLIPS]
    if len(selected) != len(CLIPS):
        raise ValueError('All four reviewed development videos are required.')
    models = LiveModels()
    rows = []
    try:
        models.teammate = DiagnosticHumanEngine()
        for clip in selected:
            for variant in ('current-3.2fps', 'script-default-stride3'):
                print(f"Comparing {clip['id']} / {variant}", flush=True)
                row = replay(clip, models, variant)
                if variant == 'current-3.2fps':
                    original = next(r for r in baseline['clips'] if r['id'] == clip['id'])
                    for name in ('decoded_frames', 'sampled_frames', 'maximum_reliable_pose_run',
                                 'scored_person_windows', 'candidate_counts', 'predictions'):
                        if row[name] != original[name]:
                            raise ValueError(f'Current cadence failed to reproduce {clip["id"]}: {name}')
                rows.append(row)
                print(json.dumps({k: row[k] for k in ('id', 'variant', 'sampling_fps', 'scored_person_windows',
                                 'maximum_reliable_pose_run', 'candidate_counts', 'maximum_class_scores')}), flush=True)
    finally:
        if models.teammate:
            models.teammate.close()
    if (manifest_hash(load_manifest()) != initial_manifest or model_hashes() != initial_models or
            sha256_file(baseline_path) != baseline_sha or
            any(sha256_file(ROOT/p) != digest for p, digest in initial_code.items())):
        raise ValueError('Inputs, original evaluation or code changed during comparison.')
    result = {'test': 'Full saved-video cadence and pose-reset development experiment',
              'run_at_utc': datetime.now(timezone.utc).isoformat(), 'manifest_sha256': initial_manifest,
              'baseline_sha256': baseline_sha, 'model_file_hashes': initial_models,
              'code_sha256': initial_code, 'rows': rows,
              'policy': {'pose_window': 30, 'threshold': .8, 'margin': .1, 'confirmation_windows': 2,
                         'tracker_and_pose_gates': 'unchanged default live policy'},
              'training_performed': False, 'live_settings_modified': False, 'production_database_modified': False,
              'camera_started': False, 'external_alerts': 'disabled',
              'limitations': ['Every-third-frame cadence is an upstream script default, not a confirmed checkpoint setting.',
                              'Upstream extraction keeps the highest-confidence person and omits missing poses; sequence creation does not reject identity changes or time gaps. This replay retains strict per-person continuity.',
                              'Previously consumed development sources, not new independent accuracy evidence.',
                              'The compilation has no actor or interval labels; scored tracks are not verified fighting actors.',
                              'Fall references are unknown; no fall correctness or stampede metric is measured.',
                              'Rejection counts classify the first failed gate per pose row, including empty low-score MoveNet slots.',
                              'History reset reasons distinguish absent tracks from rejected poses, not verified identity-switch causes.']}
    write_json(OUTPUT, result)
    print('Saved offline comparison: '+str(OUTPUT), flush=True)
    return result


if __name__ == '__main__':
    compare()
