"""Clip-level evaluation with explicit unknown labels and grouped split checks."""
from collections import defaultdict
import hashlib
import json
import math
from pathlib import Path

from shared.live_incidents import THRESHOLDS
from shared.incidents import sha256_file

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT/'data/evaluation/manifest.json'
REPORT = ROOT/'storage/evaluation/latest.json'
MODEL_FILES = ('artifacts/models/accident.pt', 'artifacts/models/fight/violence_yolo.onnx',
               'artifacts/models/fight/temporal_classifier.onnx', 'artifacts/models/fight/temporal_classifier.onnx.data')


def model_file_hashes(root=ROOT):
    return {name: sha256_file(Path(root)/name) for name in MODEL_FILES}


def manifest_hash(manifest):
    return hashlib.sha256(json.dumps(manifest, sort_keys=True, allow_nan=False).encode()).hexdigest()


def validate_manifest(manifest, root=ROOT):
    if manifest.get('schema_version') != 1 or not isinstance(manifest.get('clips'), list) or not manifest['clips']:
        raise ValueError('A schema_version 1 manifest with at least one clip is required.')
    ids, groups, hashes = set(), defaultdict(set), defaultdict(set)
    for clip in manifest['clips']:
        identifier = clip.get('id')
        if not isinstance(identifier, str) or not identifier.strip() or identifier in ids:
            raise ValueError('Clip IDs must be nonempty and unique.')
        ids.add(identifier)
        if clip.get('split') not in {'development', 'test', 'train'}:
            raise ValueError('Choose development, test or train for each clip.')
        group = clip.get('source_group')
        if not isinstance(group, str) or not group.strip():
            raise ValueError('A source_group identifying the original video is required.')
        path = (Path(root)/clip.get('path', '')).resolve()
        if not path.is_relative_to((Path(root)/'data/evaluation').resolve()) or not path.is_file():
            raise ValueError('Evaluation videos must exist inside data/evaluation.')
        labels = clip.get('labels', {})
        if set(labels) != set(THRESHOLDS) or any(value is not None and type(value) is not bool for value in labels.values()):
            raise ValueError('Each detector label must be true, false or null (unknown).')
        if any(value is not None for value in labels.values()) and not clip.get('label_basis', '').strip():
            raise ValueError('Known labels require a label_basis describing their source.')
        groups[group].add(clip['split'])
        digest = clip.get('source_sha256')
        if not isinstance(digest, str) or len(digest) != 64 or any(c not in '0123456789abcdef' for c in digest):
            raise ValueError('Each clip requires its expected SHA-256.')
        hashes[digest].add(clip['split'])
    if any(len(splits) > 1 for splits in (*groups.values(), *hashes.values())):
        raise ValueError('Original videos and duplicate file hashes cannot cross dataset splits.')
    return manifest


def load_manifest(path=MANIFEST, root=ROOT):
    return validate_manifest(json.loads(Path(path).read_text(encoding='utf-8')), root)


def save_manifest(manifest, path=MANIFEST, root=ROOT):
    validate_manifest(manifest, root)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix('.json.part')
    temporary.write_text(json.dumps(manifest, indent=2, allow_nan=False), encoding='utf-8')
    temporary.replace(path)


class ClipDecision:
    """Same threshold, two-sample and gap rules as live candidate presence."""
    def __init__(self, kind):
        self.threshold, self.strict = THRESHOLDS[kind]
        self.previous_time = None
        self.previous_valid = False
        self.run = 0
        self.found = False
        self.scorable = False
        self.valid_samples = 0
        self.maximum_score = None

    def append(self, timestamp, score):
        if not math.isfinite(timestamp) or timestamp < 0 or self.previous_time is not None and timestamp <= self.previous_time:
            raise ValueError('Sample timestamps must be finite and increasing.')
        if score is not None and (not math.isfinite(score) or not 0 <= score <= 1):
            raise ValueError('Scores must be finite values in 0..1 or unknown.')
        adjacent = self.previous_time is not None and timestamp-self.previous_time <= 0.7
        valid = score is not None
        self.scorable |= adjacent and valid and self.previous_valid
        if valid:
            self.valid_samples += 1
            self.maximum_score = max(score, self.maximum_score if self.maximum_score is not None else score)
        positive = valid and (score > self.threshold if self.strict else score >= self.threshold)
        self.run = (self.run+1 if adjacent else 1) if positive else 0
        self.found |= self.run >= 2
        self.previous_time, self.previous_valid = timestamp, valid

    @property
    def prediction(self):
        return self.found if self.scorable else None


def metrics(rows, kind, split):
    chosen = [row for row in rows if row['split'] == split]
    included = [row for row in chosen if row['status'] == 'complete' and
                row['labels'][kind] is not None and row['predictions'][kind] is not None]
    counts = {'tp': 0, 'fp': 0, 'tn': 0, 'fn': 0}
    for row in included:
        truth, predicted = row['labels'][kind], row['predictions'][kind]
        counts['tp' if truth and predicted else 'fn' if truth else 'fp' if predicted else 'tn'] += 1
    tp, fp, tn, fn = (counts[key] for key in ('tp', 'fp', 'tn', 'fn'))
    both_classes = tp+fn > 0 and tn+fp > 0
    return {**counts, 'total_clips': len(chosen), 'evaluated_clips': len(included),
            'excluded_clips': len(chosen)-len(included),
            'original_source_groups': len({row['source_group'] for row in included}),
            'positive_clips': tp+fn, 'negative_clips': tn+fp,
            'precision': tp/(tp+fp) if tp+fp and both_classes else None,
            'recall': tp/(tp+fn) if tp+fn else None,
            'specificity': tn/(tn+fp) if tn+fp else None,
            'f1': 2*tp/(2*tp+fp+fn) if 2*tp+fp+fn and both_classes else None,
            'accuracy': (tp+tn)/len(included) if both_classes else None,
            'accuracy_status': 'Preliminary clip-level measurement' if both_classes else 'Need scored positive and negative clips for accuracy, precision and F1'}


def report_metrics(rows):
    return {split: {kind: metrics(rows, kind, split) for kind in THRESHOLDS}
            for split in ('development', 'test')}


def update_labels(identifier, labels, reviewer, path=MANIFEST, root=ROOT):
    reviewer = reviewer.strip()
    if not 1 <= len(reviewer) <= 80 or any(ord(char) < 32 for char in reviewer):
        raise ValueError('Enter a reviewer name of 1 to 80 characters.')
    manifest = load_manifest(path, root)
    clip = next((clip for clip in manifest['clips'] if clip['id'] == identifier), None)
    if clip is None:
        raise ValueError('Clip does not exist.')
    clip['labels'] = dict(labels)
    clip['label_basis'] = f'Manual whole-clip review by {reviewer} (self-reported)'
    save_manifest(manifest, path, root)
