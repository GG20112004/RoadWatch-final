"""Reuse the teammate's learned weights with genuine MoveNet pose inputs."""
import base64
from collections import deque
import json
import math
import os
from pathlib import Path
import queue
import subprocess
import threading

import cv2
import numpy as np

from edge.teammate_pose_model import ROOT, PINNED_FILES, TeammatePoseModel, normalize_pose_batch
from shared.scene_rules import box_iou

POLICY = 'teammate-movenet-cnn-lstm-v1'
THRESHOLD = 0.8


class MoveNetClient:
    """One isolated CPU process, bounded waits, no image files or cloud calls."""
    def __init__(self):
        interpreter = ROOT / '.venv-hads/Scripts/python.exe'
        if not interpreter.is_file():
            raise RuntimeError('Teammate MoveNet environment is missing. Run scripts/setup_teammate_model.ps1.')
        self.lock = threading.Lock()
        self.responses = queue.Queue(maxsize=2)
        self.process = subprocess.Popen([str(interpreter), '-u', str(ROOT / 'scripts/teammate_movenet_worker.py')],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            text=True, encoding='utf-8', bufsize=1,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
        self.reader = threading.Thread(target=self._read, daemon=True)
        self.reader.start()
        try:
            if self.responses.get(timeout=60) != {'ready': True}:
                raise RuntimeError('MoveNet startup failed')
        except Exception:
            self.close()
            raise RuntimeError('Could not load the local MoveNet extractor') from None

    def _read(self):
        try:
            for line in self.process.stdout:
                self.responses.put(json.loads(line), timeout=1)
        except Exception:
            pass
        finally:
            try:
                self.responses.put({'error': 'MoveNet worker stopped'}, timeout=1)
            except queue.Full:
                pass

    def infer(self, frame):
        height, width = frame.shape[:2]
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        request = {'width': width, 'height': height, 'rgb': base64.b64encode(rgb.tobytes()).decode('ascii')}
        del rgb
        with self.lock:
            if self.process.poll() is not None:
                raise RuntimeError('MoveNet worker is unavailable')
            try:
                self.process.stdin.write(json.dumps(request) + '\n')
                self.process.stdin.flush()
                result = self.responses.get(timeout=10)
            except Exception:
                self.close()
                raise RuntimeError('MoveNet inference timed out or stopped') from None
        if 'error' in result:
            raise RuntimeError('MoveNet inference failed')
        return result

    def close(self):
        if self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait(timeout=2)
        if self.process.stdin:
            self.process.stdin.close()
        if self.process.stdout:
            self.process.stdout.close()


def match_movenet_people(result, objects):
    """Require unambiguous pose-to-person box matches; preserve padded input xy."""
    transform = result['transform']
    width, height = transform['resized_width'], transform['resized_height']
    if width <= 0 or height <= 0:
        return {}
    people = [obj for obj in objects if obj['class_name'] == 'person']
    proposed = []
    for row in result['people']:
        row = np.asarray(row, dtype=np.float32)
        if row.shape != (56,) or not np.isfinite(row).all():
            continue
        raw = row[:51].reshape(17, 3)
        pose = np.stack((np.clip(raw[:, 1], 0, 1), np.clip(raw[:, 0], 0, 1), raw[:, 2]), axis=1)
        if (row[55] < .25 or pose[:, 2].mean() < .35 or
                (pose[5:, 2] >= .3).sum() < 8 or (pose[[5, 6, 11, 12], 2] < .3).any()):
            continue
        y1, x1, y2, x2 = row[51:55]
        box = np.clip([(x1 * 256 - transform['left']) / width,
                       (y1 * 256 - transform['top']) / height,
                       (x2 * 256 - transform['left']) / width,
                       (y2 * 256 - transform['top']) / height], 0, 1).tolist()
        ranked = sorted([(box_iou(box, obj['box']), obj) for obj in people], key=lambda item: item[0], reverse=True)
        if not ranked or ranked[0][0] < .3 or len(ranked) > 1 and ranked[0][0] - ranked[1][0] < .1:
            continue
        proposed.append((ranked[0][1]['track_id'], pose))
    # Two poses competing for one track are ambiguous; accept neither.
    counts = {key: sum(other == key for other, _ in proposed) for key, _ in proposed}
    return {key: pose for key, pose in proposed if counts[key] == 1}


class HumanPoseWindow:
    """Camera-local, identity-specific history and two-window confirmation."""
    def __init__(self):
        self.tracks = {}
        self.last_time = None

    def update(self, timestamp, matched, objects, classifier):
        if not math.isfinite(timestamp) or timestamp < 0 or self.last_time is not None and timestamp <= self.last_time:
            raise ValueError('Human pose timestamps must increase')
        if self.last_time is not None and timestamp - self.last_time > .7:
            self.tracks.clear()
        self.last_time = timestamp
        self.tracks = {key: state for key, state in self.tracks.items() if timestamp - state['seen'] <= 10}
        if len(self.tracks) > 128:
            self.tracks.clear()
        for key, state in self.tracks.items():
            if key not in matched:
                state['samples'].clear()
                state['run'] = 0
                state['normal_run'] = 0
        ready, rows = [], []
        for key, pose in matched.items():
            state = self.tracks.setdefault(key, {'samples': deque(maxlen=30), 'seen': timestamp,
                'run': 0, 'label': None, 'sent': set(), 'normal_run': 0})
            state['seen'] = timestamp
            state['samples'].append((timestamp, pose.copy()))
            rows.append({'track_id': key, 'frames': len(state['samples']), 'scores': None})
            if len(state['samples']) == 30:
                ready.append(key)
        candidates = []
        if ready:
            batch = normalize_pose_batch(np.array([[pose for _, pose in self.tracks[key]['samples']] for key in ready]))
            scores = classifier.predict_normalized(batch)
            object_lookup = {obj['track_id']: obj for obj in objects}
            for key, probabilities in zip(ready, scores):
                state = self.tracks[key]
                values = dict(zip(classifier.classes, map(float, probabilities)))
                row = next(row for row in rows if row['track_id'] == key)
                row.update(scores=values, window_seconds=timestamp - state['samples'][0][0])
                ranking = np.argsort(probabilities)
                label = classifier.classes[int(ranking[-1])]
                high = label in ('fall', 'fighting') and probabilities[ranking[-1]] >= THRESHOLD and probabilities[ranking[-1]] - probabilities[ranking[-2]] >= .1
                if label == 'normal':
                    state['normal_run'] += 1
                    if state['normal_run'] >= 2:
                        state['sent'].clear()
                else:
                    state['normal_run'] = 0
                state['run'] = state['run'] + 1 if high and state['label'] == label else 1 if high else 0
                if state['run'] == 1:
                    state['candidate_start'] = state['samples'][0][0]
                state['label'] = label
                if state['run'] >= 2 and label not in state['sent']:
                    state['sent'].add(label)
                    candidates.append({'kind': 'fight' if label == 'fighting' else 'fall', 'track_id': key,
                        'start': state['candidate_start'], 'end': timestamp, 'object': object_lookup[key],
                        'policy': POLICY, 'sample_count': 31, 'model_score': values[label], 'class_scores': values,
                        'reason': f'Teammate trained CNN–LSTM: {label} score >= {THRESHOLD} in two overlapping 30-pose windows; unvalidated live cadence.'})
        for obj in objects:
            if obj['class_name'] == 'person' and obj['track_id'] not in matched:
                rows.append({'track_id': obj['track_id'], 'frames': 0, 'scores': None,
                             'pose_status': 'Missing, low-quality or ambiguous pose'})
        report = {'status': 'Scoring' if ready else 'Waiting for 30 reliable poses of the same tracked person',
                  'people': rows, 'threshold': THRESHOLD, 'measured_accuracy': None,
                  'input': 'MoveNet MultiPose; training square coordinates and hip/shoulder normalization',
                  'timing': 'Actual window duration is shown; checkpoint training cadence is not yet confirmed.'}
        return candidates, report


class TeammateHumanEngine:
    def __init__(self):
        self.classifier = TeammatePoseModel()
        self.extractor = MoveNetClient()
        self.version = 'teammate-cnn-lstm:' + PINNED_FILES['group1-shard1of1.bin'] + ';movenet-native-v1'

    def infer(self, frame, objects, timestamp, window):
        result = self.extractor.infer(frame)
        matched = match_movenet_people(result, objects)
        candidates, report = window.update(timestamp, matched, objects, self.classifier)
        report['pose_inference_ms'] = result['inference_ms']
        report['backend'] = result.get('backend', 'CPU')
        return candidates, report

    def close(self):
        self.extractor.close()
