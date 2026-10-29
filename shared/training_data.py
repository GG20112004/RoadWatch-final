"""Reviewed temporal windows for offline training; never infer truth from folders."""
from collections import defaultdict
import hashlib
import json
import math
from pathlib import Path
import re

from shared.incidents import sha256_file

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / 'data/training/manifest.json'
CLASSES = {'accident', 'fight', 'fall', 'stalled', 'wrong_way', 'crowd_risk'}


def wts_group(name):
    """Keep views and normal trims of one recording together, across cameras."""
    parts = name.replace('\\', '/').split('/')
    scenario = parts[3] if 'normal_trimmed' in parts else parts[2]
    # Normal trim names include original date/time, then camera and event IDs.
    return 'wts:' + scenario.split('_normal_')[0] if '_normal_' in scenario else 'wts:' + scenario


def digest_manifest(manifest):
    return hashlib.sha256(json.dumps(manifest, sort_keys=True, allow_nan=False).encode()).hexdigest()


def inspect_manifest(manifest, root=ROOT, verify_files=True):
    """Return actionable blockers, including class balance and split leakage."""
    issues, counts = [], {}
    classes = manifest.get('classes', [])
    if (manifest.get('schema_version') != 1 or not isinstance(classes, list) or
            not classes or any(c not in CLASSES for c in classes) or len(set(classes)) != len(classes)):
        return {'ready': False, 'issues': ['Expected schema_version 1 and unique supported classes.'], 'counts': {}}
    windows = manifest.get('windows')
    if not isinstance(windows, list) or not windows:
        return {'ready': False, 'issues': ['No reviewed video windows.'], 'counts': {}}
    ids, groups, hashes, paths = set(), defaultdict(set), defaultdict(set), defaultdict(set)
    known = defaultdict(lambda: {True: [], False: []})
    verified = {}
    base = (Path(root) / 'data/training/videos').resolve()
    for row in windows:
        if not isinstance(row, dict):
            issues.append('Window record must be an object.')
            continue
        identifier = row.get('id')
        if not isinstance(identifier, str) or not identifier.strip() or identifier in ids:
            issues.append('Window IDs must be nonempty and unique.')
        ids.add(str(identifier))
        prefix = str(identifier) + ': '
        split, group = row.get('split'), row.get('source_group')
        if split not in {'train', 'val', 'test'}:
            issues.append(prefix + 'split must be train, val or test.')
        if not isinstance(group, str) or not group.strip():
            issues.append(prefix + 'source_group must identify the original recording.')
            group = 'unknown:' + str(identifier)
        groups[group].add(str(split))
        wts_name = row.get('wts_relative_path')
        if wts_name:
            try:
                expected_group = wts_group(wts_name)
            except (AttributeError, IndexError):
                issues.append(prefix + 'invalid WTS relative path.')
            else:
                if group != expected_group:
                    issues.append(prefix + 'WTS views/trims must share the derived original-recording group.')
        name = row.get('path')
        file = (Path(root) / name).resolve() if isinstance(name, str) and name else None
        if file is None or not file.is_relative_to(base):
            issues.append(prefix + 'video path must be inside data/training/videos.')
        else:
            paths[str(file)].add(str(split))
        digest = row.get('source_sha256')
        if not isinstance(digest, str) or re.fullmatch('[0-9a-f]{64}', digest) is None:
            issues.append(prefix + 'source SHA-256 has not been registered.')
        else:
            hashes[digest].add(str(split))
        if verify_files and file is not None and file.is_relative_to(base):
            if not file.is_file():
                issues.append(prefix + 'video not downloaded.')
            elif file not in verified:
                verified[file] = sha256_file(file)
            if file in verified and digest != verified[file]:
                issues.append(prefix + 'video bytes do not match the registered SHA-256.')
        start, end = row.get('start_seconds'), row.get('end_seconds')
        if (type(start) not in {int, float} or type(end) not in {int, float} or
                not math.isfinite(start) or not math.isfinite(end) or start < 0 or end <= start):
            issues.append(prefix + 'reviewed start/end seconds are required.')
        labels = row.get('labels')
        if not isinstance(labels, dict) or set(labels) != set(classes) or any(
                v is not None and type(v) is not bool for v in labels.values()):
            issues.append(prefix + 'each selected class needs true, false or null (unknown).')
            continue
        if any(v is not None for v in labels.values()) and (not str(row.get('reviewer') or '').strip() or
                not str(row.get('label_basis') or '').strip()):
            issues.append(prefix + 'known labels require reviewer and label_basis.')
        for kind, value in labels.items():
            if value is not None:
                known[split, kind][value].append(group)
    for mapping, description in ((groups, 'Original recording'), (hashes, 'Identical video'), (paths, 'Video path')):
        for key, splits in mapping.items():
            if len(splits) > 1:
                issues.append(f'{description} crosses splits: {key}')
    for split in ('train', 'val'):
        counts[split] = {}
        for kind in classes:
            bucket = known[split, kind]
            counts[split][kind] = {'positive_windows': len(bucket[True]), 'negative_windows': len(bucket[False]),
                                  'positive_groups': len(set(bucket[True])), 'negative_groups': len(set(bucket[False]))}
            if len(set(bucket[True])) < 2 or len(set(bucket[False])) < 2:
                issues.append(f'{split}/{kind}: need reviewed positives and negatives from at least two original recordings each.')
    try:
        fingerprint = digest_manifest(manifest)
    except (TypeError, ValueError):
        issues.append('Manifest contains values that cannot be fingerprinted as finite JSON.')
        fingerprint = None
    return {'ready': not issues, 'issues': issues, 'counts': counts,
            'manifest_sha256': fingerprint,
            'limitation': 'Minimum pilot checks only; this sample size cannot establish deployment accuracy.'}


def load_ready(path=MANIFEST, root=ROOT):
    manifest = json.loads(Path(path).read_text(encoding='utf-8'))
    check = inspect_manifest(manifest, root)
    if not check['ready']:
        raise ValueError('Training data is not ready:\n' + '\n'.join(check['issues']))
    return manifest
