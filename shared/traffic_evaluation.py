"""Separate video labels/settings for highway and crowd rule evaluation."""
from copy import deepcopy
from datetime import datetime, timezone
import json
import math
from pathlib import Path

from shared.evaluation import ROOT, manifest_hash, metrics
from shared.incidents import sha256_file
from shared.traffic_rules import TYPES, validate_traffic_config

MANIFEST = ROOT / 'data/evaluation/traffic_rules_manifest.json'
REPORT = ROOT / 'storage/traffic_evaluation/latest.json'
MODEL = 'artifacts/models/road_objects_yolov8n.pt'
MODEL_SHA256 = '31e20dde3def09e2cf938c7be6fe23d9150bbbe503982af13345706515f2ef95'
CODE_FILES = ('shared/traffic_rules.py', 'edge/scene_tracker.py', 'edge/evaluate_traffic.py',
              'shared/traffic_evaluation.py', 'shared/alert_policy.py', 'shared/scene_events.py')
LABEL_NAMES = {'stalled': 'Stationary vehicle in the selected moving lane',
               'wrong_way': 'Vehicle moving against the selected lane direction',
               'crowd': 'Crowd behaviour requiring review'}


def source_timestamps(clip, root=ROOT, expected_frames=None):
    """Optional original capture clock for previews encoded at a nominal FPS."""
    path, digest = clip.get('source_clock_path'), clip.get('source_clock_sha256')
    if path is None and digest is None:
        return None
    clock_path = (Path(root) / (path or '')).resolve()
    if (not clock_path.is_relative_to((Path(root)/'data/evaluation').resolve()) or
            not clock_path.is_file() or not isinstance(digest, str) or sha256_file(clock_path) != digest):
        raise ValueError('Source capture clock is missing, outside evaluation, or differs from its fingerprint.')
    clock = json.loads(clock_path.read_text(encoding='utf-8'))
    times, original = clock.get('relative_seconds'), clock.get('source_timestamps_ms')
    if (clock.get('schema_version') != 1 or not isinstance(times, list) or len(times) < 4 or
            not isinstance(original, list) or len(times) != len(original) or
            expected_frames is not None and len(times) != expected_frames):
        raise ValueError('Source capture clock must match every decoded video frame.')
    if (any(type(value) not in (int, float) or not math.isfinite(value) for value in times) or
            any(type(value) is not int for value in original) or times[0] != 0 or
            any(not 0 < right-left <= .7+1e-9 for left, right in zip(times, times[1:])) or
            any(abs(value-(milliseconds-original[0])/1000) > 1e-9 for value, milliseconds in zip(times, original))):
        raise ValueError('Source capture timestamps must be finite, continuous and consistent with original milliseconds.')
    return times


def validate_manifest(manifest, root=ROOT):
    if manifest.get('schema_version') != 1 or not isinstance(manifest.get('clips'), list) or not manifest['clips']:
        raise ValueError('A nonempty traffic evaluation manifest is required.')
    ids, group_splits, hash_splits = set(), {}, {}
    for clip in manifest['clips']:
        identifier = clip.get('id')
        if not isinstance(identifier, str) or not identifier.strip() or identifier in ids:
            raise ValueError('Video IDs must be nonempty and unique.')
        ids.add(identifier)
        path = (Path(root) / clip.get('path', '')).resolve()
        if not path.is_relative_to((Path(root) / 'data/evaluation').resolve()) or not path.is_file():
            raise ValueError('Videos must exist inside data/evaluation.')
        if clip.get('split') not in {'development', 'test', 'train'}:
            raise ValueError('Choose development, test or train.')
        group, digest = clip.get('source_group'), clip.get('source_sha256')
        if not isinstance(group, str) or not group.strip():
            raise ValueError('An original source group is required.')
        if not isinstance(digest, str) or len(digest) != 64 or any(c not in '0123456789abcdef' for c in digest):
            raise ValueError('Each video needs its expected SHA-256.')
        group_splits.setdefault(group, set()).add(clip['split'])
        hash_splits.setdefault(digest, set()).add(clip['split'])
        labels = clip.get('labels', {})
        if set(labels) != set(TYPES) or any(v is not None and type(v) is not bool for v in labels.values()):
            raise ValueError('Each traffic label must be true, false or unknown.')
        config = validate_traffic_config(clip.get('config'))
        if clip.get('config') != config:
            raise ValueError('Each video needs its full validated rule configuration.')
        if type(clip.get('config_reviewed')) is not bool:
            raise ValueError('Configuration review must be explicit.')
        source_timestamps(clip, root)
        for kind, label in labels.items():
            if label is not None and (not clip['config_reviewed'] or not clip.get('label_basis', '').strip()):
                raise ValueError('Known labels need reviewed areas/direction and a label source.')
    if any(len(splits) > 1 for splits in (*group_splits.values(), *hash_splits.values())):
        raise ValueError('Original videos and duplicate bytes cannot cross splits.')
    return manifest


def load_manifest(path=MANIFEST, root=ROOT):
    return validate_manifest(json.loads(Path(path).read_text(encoding='utf-8')), root)


def save_manifest(manifest, path=MANIFEST, root=ROOT):
    from edge.prepare_detrac import write_json
    validate_manifest(manifest, root)
    write_json(Path(path), manifest)


def prepare_manifest(path=MANIFEST, root=ROOT):
    """Reuse cached videos. Accident/fight labels do not label these rules."""
    if Path(path).exists():
        return load_manifest(path, root)
    from shared.evaluation import load_manifest as load_incident_manifest
    sources = load_incident_manifest(Path(root) / 'data/evaluation/manifest.json', root)
    selected = []
    for source in sources['clips']:
        if source['id'] not in {'traffic-review-01', 'traffic-review-02', 'walking-review'}:
            continue
        if sha256_file(Path(root) / source['path']) != source['source_sha256']:
            raise ValueError('Starter video bytes differ from their earlier provenance.')
        traffic = source['id'].startswith('traffic-')
        lane = [.05, .3, .43, .95] if source['id'] == 'traffic-review-01' else [.1, .55, .43, .96]
        config = validate_traffic_config({'fixed_camera': True, 'stalled_enabled': traffic,
                                         'wrong_way_enabled': traffic, 'crowd_enabled': not traffic,
                                         'direction': 'Down', 'lane': lane,
                                         'crowd_zone': [.25, .25, .98, .98]})
        selected.append({key: deepcopy(source[key]) for key in ('id', 'path', 'source_group', 'source_sha256', 'source_url', 'training_overlap')})
        selected[-1].update(split='development', config=config, config_reviewed=False,
                            labels=dict.fromkeys(TYPES), label_basis='',
                            configuration_basis='Draft areas from sampled-frame inspection; whole-video direction/area review pending.')
    manifest = {'schema_version': 1, 'clips': selected,
                'label_scope': 'Stationary-in-lane, opposing lane travel and crowd behaviour requiring review; not mechanical breakdown or calibrated stampede probability.'}
    save_manifest(manifest, path, root)
    return manifest


def update_review(identifier, config, labels, reviewer, notes, path=MANIFEST, root=ROOT):
    reviewer, notes = reviewer.strip(), notes.strip()
    if not 1 <= len(reviewer) <= 80 or any(ord(c) < 32 for c in reviewer):
        raise ValueError('Enter a reviewer name of 1 to 80 characters.')
    if not 1 <= len(notes) <= 1000:
        raise ValueError('Briefly describe what you saw and why these areas/direction fit.')
    manifest = load_manifest(path, root)
    clip = next((c for c in manifest['clips'] if c['id'] == identifier), None)
    if clip is None:
        raise ValueError('Video does not exist.')
    if sha256_file(Path(root) / clip['path']) != clip['source_sha256']:
        raise ValueError('Source video changed; restore the registered bytes before review.')
    clip.update(config=validate_traffic_config(config), config_reviewed=True, labels=dict(labels),
                label_basis=f'Manual whole-video review by {reviewer} (self-reported): {notes}',
                configuration_basis=f'Areas, direction and settings reviewed by {reviewer}: {notes}',
                reviewed_at_utc=datetime.now(timezone.utc).isoformat())
    save_manifest(manifest, path, root)


def predictions_for(clip, duration, samples, found, usable_crowd_fraction):
    predictions, reasons = {}, {}
    for kind in TYPES:
        if not clip['config'][kind + '_enabled']:
            prediction, reason = None, 'Disabled for this video'
        elif not clip['config_reviewed']:
            prediction, reason = None, 'Draft configuration: review areas and direction before scoring'
        elif found[kind]:
            prediction, reason = True, 'Confirmed rule candidate'
        elif kind == 'stalled' and duration < clip['config']['stalled_seconds']:
            prediction, reason = None, 'Video is shorter than the configured stationary wait'
        elif kind == 'crowd' and (duration < 3 or usable_crowd_fraction < .8):
            prediction, reason = None, 'Need usable crowd observations for at least 80% of samples after warm-up'
        elif duration < 1.3 or samples < 4:
            prediction, reason = None, 'Insufficient sampled duration'
        else:
            prediction, reason = False, 'No confirmed rule candidate in the scored video'
        predictions[kind], reasons[kind] = prediction, reason
    return predictions, reasons


def report_metrics(rows):
    return {split: {kind: metrics(rows, kind, split) for kind in TYPES} for split in ('development', 'test')}


def report_is_current(report, manifest, root=ROOT):
    for clip in manifest['clips']:
        source_timestamps(clip, root)
    return (report.get('manifest_sha256') == manifest_hash(manifest)
            and report.get('model_sha256') == sha256_file(Path(root) / MODEL)
            and all(sha256_file(Path(root) / c['path']) == c['source_sha256'] for c in manifest['clips'])
            and report.get('code_sha256') == {name: sha256_file(Path(root) / name) for name in CODE_FILES})
