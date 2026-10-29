"""Build the SCFD fight-pilot training manifest (Claude, 19 Oct 2026).

Train/validation only: SCFD is in the teammate model's training lineage, so it can
never be used in a final fight test. Labels are the publisher's folder labels
(fight / noFight), not frame-reviewed. Every clip is verified against Codex's
download receipt before use. Originals in data/external/scfd/raw are not modified;
verified copies go to data/training/videos/scfd/ (the trainer only reads there).

Run from the project root with the main project interpreter:
    & $roadPython work\\scfd_pilot\\build_scfd_manifest.py
"""
from collections import defaultdict
import hashlib
import json
import math
from pathlib import Path
import random
import re
import shutil

import cv2

ROOT = Path(__file__).resolve().parents[2]
RECEIPT = ROOT / 'data/external/scfd/receipt.json'
DEST = ROOT / 'data/training/videos/scfd'
MANIFEST = ROOT / 'data/training/scfd-fight-pilot.json'
SUMMARY = ROOT / 'storage/training/scfd-pilot-build.json'
SEED = 154
VAL_SHARE = 0.2
MAX_WINDOW = 2.0
FRAMES = 16


def sha256(path):
    with open(path, 'rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def main():
    receipt = json.loads(RECEIPT.read_text(encoding='utf-8'))
    clips, rejected = [], []
    for entry in receipt['files']:
        rel = entry['path']
        if not rel.endswith('.mp4'):
            continue
        path = ROOT / rel
        name = path.name
        folder = path.parent.name
        if folder not in ('fight', 'noFight'):
            rejected.append({'path': rel, 'reason': 'unknown publisher folder'}); continue
        if not path.is_file() or path.stat().st_size != entry['bytes'] or sha256(path) != entry['sha256']:
            rejected.append({'path': rel, 'reason': 'missing or does not match receipt'}); continue
        cap = cv2.VideoCapture(str(path))
        fps, frames = cap.get(cv2.CAP_PROP_FPS), cap.get(cv2.CAP_PROP_FRAME_COUNT)
        width, height = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        cap.release()
        if not (math.isfinite(fps) and fps > 0 and frames > 0):
            rejected.append({'path': rel, 'reason': 'unreadable video metadata'}); continue
        number = int(re.search(r'(\d+)', name).group(1))
        clips.append(dict(rel=rel, name=name, folder=folder, number=number, fps=fps, frames=int(frames),
                          duration=frames / fps, size=(width, height), sha256=entry['sha256']))

    # Byte-identical duplicates (possibly under both labels) are removed entirely.
    seen = defaultdict(list)
    for clip in clips:
        seen[clip['sha256']].append(clip)
    for digest, dupes in seen.items():
        if len(dupes) > 1:
            for clip in dupes:
                rejected.append({'path': clip['rel'], 'reason': 'byte-identical duplicate'})
    clips = [c for c in clips if len(seen[c['sha256']]) == 1]
    if not clips:
        raise SystemExit('No verified, unique SCFD clips available.')

    # Presumed original-source groups: consecutive numbers with identical fps and
    # resolution are treated as cut from one recording. Conservative heuristic;
    # the publisher does not release source-video IDs.
    groups = defaultdict(list)
    for folder in ('fight', 'noFight'):
        previous, index = None, 0
        for clip in sorted((c for c in clips if c['folder'] == folder), key=lambda c: c['number']):
            key = (clip['fps'], clip['size'])
            if previous is None or key != previous[0] or clip['number'] != previous[1] + 1:
                index += 1
            clip['group'] = f'scfd:{folder}-g{index:03d}'
            groups[folder].append(clip['group'])
            previous = (key, clip['number'])

    # Fixed window length (trainer requires equal durations) with 16 distinct frames.
    # Longest candidate window that still keeps at least 90% of clips; a few very
    # short clips must not shrink every window (0.9 s in the first run).
    window = None
    for candidate in (2.0, 1.8, 1.6, 1.4, 1.2, 1.0):
        kept = sum(c['duration'] - 0.05 >= candidate and candidate * c['fps'] >= FRAMES for c in clips)
        if kept >= 0.9 * len(clips):
            window = candidate
            break
    if window is None:
        window = math.floor(min(MAX_WINDOW, min(c['duration'] for c in clips) - 0.05) * 10) / 10
    usable = []
    for clip in clips:
        if window * clip['fps'] < FRAMES or clip['duration'] - 0.05 < window:
            rejected.append({'path': clip['rel'], 'reason': f'too short for {window}s/{FRAMES} frames'}); continue
        usable.append(clip)

    rng = random.Random(SEED)
    split_of = {}
    for folder in ('fight', 'noFight'):
        ordered = sorted(set(c['group'] for c in usable if c['folder'] == folder))
        rng.shuffle(ordered)
        target = VAL_SHARE * sum(c['folder'] == folder for c in usable)
        taken = 0
        for group in ordered:
            size = sum(c['group'] == group for c in usable)
            if taken < target:
                split_of[group] = 'val'; taken += size
            else:
                split_of[group] = 'train'

    windows = []
    for clip in usable:
        target = DEST / clip['folder'] / clip['name']
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists():
            shutil.copy2(ROOT / clip['rel'], target)
        if sha256(target) != clip['sha256']:
            raise SystemExit(f'Copy verification failed: {target}')
        start = round((clip['duration'] - window) / 2, 3)
        windows.append({
            'id': f"scfd-{clip['folder']}-{clip['name'][:-4]}",
            'path': target.relative_to(ROOT).as_posix(),
            'source_sha256': clip['sha256'],
            'source_group': clip['group'],
            'split': split_of[clip['group']],
            'start_seconds': start,
            'end_seconds': round(start + window, 3),
            'labels': {'fight': clip['folder'] == 'fight'},
            'reviewer': 'Publisher folder label (SCFD); not frame-reviewed by project',
            'label_basis': f"SCFD '{clip['folder']}' folder, repository revision {receipt.get('revision')}",
            'external_receipt': 'data/external/scfd/receipt.json',
        })

    manifest = {
        'schema_version': 1,
        'classes': ['fight'],
        'windows': windows,
        'scope': ('SCFD fight pilot. Train/validation only (teammate-model training exposure). '
                  'Mostly non-road scenes. Validation scores are not held-out test or road accuracy.'),
        'grouping': 'Consecutive clip numbers with same fps/resolution grouped as one presumed source recording.',
        'window_seconds': window,
        'seed': SEED,
    }
    MANIFEST.write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    counts = defaultdict(int)
    for w in windows:
        counts[(w['split'], 'fight' if w['labels']['fight'] else 'noFight')] += 1
    summary = {'manifest': MANIFEST.relative_to(ROOT).as_posix(), 'window_seconds': window,
               'usable_clips': len(usable), 'rejected': rejected,
               'groups': {k: len(set(v)) for k, v in groups.items()},
               'counts': {f'{a}/{b}': n for (a, b), n in sorted(counts.items())}}
    SUMMARY.parent.mkdir(parents=True, exist_ok=True)
    SUMMARY.write_text(json.dumps(summary, indent=2), encoding='utf-8')
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    main()
