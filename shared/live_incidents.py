"""Bounded live candidate groups and coordinate-only evidence persistence."""
from datetime import datetime
import hashlib
from io import BytesIO
import json
import math
from pathlib import Path
import uuid

from PIL import Image, ImageDraw

from shared.incidents import persist_events, sha256_file

POLICY = 'live-two-consecutive-v1'
THRESHOLDS = {'accident': (0.6, False), 'fight': (0.8, True)}
PALETTE = {'background': (12, 16, 28), 'accident': (255, 165, 80), 'fight': (84, 220, 182)}


def render_evidence(samples):
    """Accept numeric regions only; no camera image is an input to this renderer."""
    frames, durations = [], []
    for index, sample in enumerate(samples):
        width, height = sample['source_size']
        out_width = 640
        out_height = min(960, max(1, round(out_width * height / width)))
        canvas = Image.new('RGB', (out_width, out_height), PALETTE['background'])
        draw = ImageDraw.Draw(canvas)
        for region in sample['boxes']:
            x1, y1, x2, y2 = region['box']
            if x2 < x1 or y2 < y1:
                continue
            xy = [round(x1 * (out_width-1)), round(y1 * (out_height-1)),
                  round(x2 * (out_width-1)), round(y2 * (out_height-1))]
            color = PALETTE['accident'] if region['kind'] == 'Accident region' else PALETTE['fight']
            draw.rectangle(xy, outline=color, width=2)
        frames.append(canvas)
        delta = samples[index+1]['time_seconds'] - sample['time_seconds'] if index+1 < len(samples) else 2.5/8
        durations.append(max(10, round(delta * 1000 / 10) * 10))
    output = BytesIO()
    frames[0].save(output, format='GIF', save_all=True, append_images=frames[1:],
                   duration=durations, loop=0, optimize=False, disposal=2)
    return output.getvalue()


class LiveIncidentRecorder:
    """One recorder per camera session; unknowns/gaps end groups without becoming normal."""
    def __init__(self, root, database, camera_id, model_versions, session_id=None, location=None,
                 mode='live camera', source=None, source_sha256=None):
        if mode not in {'live camera', 'offline video replay'}:
            raise ValueError('Unknown incident recording mode.')
        if mode == 'offline video replay':
            if (not isinstance(source, str) or not source.strip() or
                    not isinstance(source_sha256, str) or len(source_sha256) != 64 or
                    any(c not in '0123456789abcdef' for c in source_sha256)):
                raise ValueError('Offline recording requires a source and its SHA-256.')
        self.root, self.database = Path(root), Path(database)
        self.mode, self.source, self.source_sha256 = mode, source, source_sha256
        self.camera_id = camera_id
        self.model_versions = dict(model_versions)
        self.location = dict(location) if location else None
        self.session_id = session_id or uuid.uuid4().hex
        self.groups = {kind: [] for kind in THRESHOLDS}
        self.previous_time = None
        self.saved_count = 0
        self.last_event_id = None

    def record(self, *, time_seconds, observed_at_utc, accident_score, fight_score, boxes, source_size):
        if not math.isfinite(time_seconds) or time_seconds < 0 or (self.previous_time is not None and time_seconds <= self.previous_time):
            raise ValueError('Live sample times must increase and be finite.')
        observation = datetime.fromisoformat(observed_at_utc.replace('Z', '+00:00'))
        if observation.utcoffset() is None:
            raise ValueError('Observation time must include a timezone.')
        width, height = source_size
        if width <= 0 or height <= 0:
            raise ValueError('Invalid source dimensions.')
        regions = []
        for region in boxes:
            coordinates = tuple(region['box'])
            if len(coordinates) != 4 or any(not math.isfinite(value) or not 0 <= value <= 1 for value in coordinates):
                raise ValueError('Regions must have four finite normalized coordinates.')
            entry = {'box':coordinates,'kind':region['kind']}
            if region.get('track_id') and region.get('class_name'):
                entry.update(track_id=str(region['track_id']),class_name=str(region['class_name']))
            regions.append(entry)
        scores = {'accident': accident_score, 'fight': fight_score}
        for score in scores.values():
            if score is not None and (not math.isfinite(score) or not 0 <= score <= 1):
                raise ValueError('Scores must be finite values in 0..1 or unavailable.')
        if self.previous_time is not None and time_seconds - self.previous_time > 0.7:
            self.flush('sampling gap')
        self.previous_time = time_seconds
        sample = {'time_seconds': time_seconds, 'observed_at_utc': observed_at_utc,
                  'boxes': regions, 'source_size': (width, height)}
        for kind, (threshold, strict) in THRESHOLDS.items():
            score = scores[kind]
            positive = score is not None and (score > threshold if strict else score >= threshold)
            if not positive:
                self._finish(kind, 'score unavailable' if score is None else 'below threshold')
                continue
            self.groups[kind].append({**sample, 'score': score})
            # Bound memory and evidence length even during an indefinitely high score.
            if len(self.groups[kind]) >= 32:
                self._finish(kind, '32-sample limit')

    def flush(self, reason='camera stopped'):
        for kind in THRESHOLDS:
            self._finish(kind, reason)

    def _finish(self, kind, reason):
        group = self.groups[kind]
        self.groups[kind] = []
        if len(group) < 2:
            return
        event = self.save_group(kind, group, reason)
        if event is not None:
            self.saved_count += 1
            self.last_event_id = event['event_id']

    def save_group(self, kind, group, reason):
        threshold, strict = THRESHOLDS[kind]
        identity = {'policy_version': POLICY, 'tracker_session': self.session_id,
                    'camera_id': self.camera_id, 'incident_type': 'Suspected accident' if kind == 'accident' else 'Suspected fight',
                    'model_version': self.model_versions[kind], 'threshold': threshold,
                    'strict_threshold': strict, 'start_seconds': group[0]['time_seconds'],
                    'end_seconds': group[-1]['time_seconds']}
        if self.mode == 'offline video replay':
            identity.update(mode=self.mode, source_sha256=self.source_sha256)
        event_id = hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()
        evidence_bytes = render_evidence(group)
        evidence_hash = hashlib.sha256(evidence_bytes).hexdigest()
        path = self.root / 'storage/evidence/live' / f'{event_id}.gif'
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists():
            if sha256_file(path) != evidence_hash:
                raise RuntimeError('Existing evidence differs; refusing to overwrite it.')
        else:
            temporary = path.with_suffix('.gif.part')
            temporary.write_bytes(evidence_bytes)
            temporary.replace(path)
        event = {'event_id': event_id, **identity, 'mode': self.mode,
                 'source': self.source if self.mode == 'offline video replay' else 'Live camera session',
                 'sample_count': len(group), 'minimum_consecutive_samples': 2,
                 'maximum_model_score': max(sample['score'] for sample in group),
                 'score_meaning': 'Uncalibrated model score; not a confirmed incident probability',
                 'status': 'Candidate - needs review', 'location': self.location,
                 'location_status': 'User-configured camera location; not verified incident coordinates' if self.location else 'Camera location not configured',
                 'observed_start_utc': group[0]['observed_at_utc'], 'observed_end_utc': group[-1]['observed_at_utc'],
                 'time_meaning': 'Session-relative sample times and local processing timestamps; not verified physical occurrence times',
                 'group_end_reason': reason,
                 'evidence': {'path': path.relative_to(self.root).as_posix(), 'sha256': evidence_hash,
                              'kind': 'Private live detection boxes on a blank canvas',
                              'coverage': 'Above-threshold sample group only; no original images, pre-roll or post-roll. Identical GIF frames may be combined.'},
                 'ledger_status': 'Not recorded on blockchain', 'emergency_request_status': 'Not submitted'}
        if self.mode == 'offline video replay':
            event['time_meaning'] = 'Source video sample times; UTC timestamps record offline processing, not verified occurrence times'
            event['evidence']['kind'] = 'Private offline detection boxes on a blank canvas'
        event['tracked_objects'] = sorted({(box['track_id'],box['class_name']) for sample in group for box in sample['boxes'] if box.get('track_id')})
        event['tracking_context_meaning'] = 'Camera-session object IDs and classes observed during candidate samples. These do not identify participants or establish collision contact. Overlap is never an incident trigger.'
        inserted, _ = persist_events(self.database, [event])
        return event if inserted else None
