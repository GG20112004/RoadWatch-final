"""Stage 2 of the TAD accident set (Claude, 19 Oct 2026): reviewed windows -> splits -> frozen test.

Inputs (never edited here):
  work/tad_accident/inventory.json        receipt-verified TAD videos + footage/scene groups
  work/tad_accident/review_verdicts.json  Claude's visual review (acc / clr time ranges per video)
Rules:
  * Recording group = inventory group (shared footage / same camera, incl. consumed and
    overlap-risky reference clips) joined with the reviewer's same_recording aliases.
    A group never crosses train / val / test.
  * Positive window (accident true): 2 s inside an `acc` range (collision or aftermath in view),
    up to 4 per video. Negative window: 2 s inside a `clr` range, up to 3 per accident video
    (hard negatives from the same scene before the crash) and 4 per normal video.
  * verdict "exclude" videos are unused. Low-confidence NORMAL videos are unused (possible
    incident). Low-confidence accident videos are train/val only.
  * FROZEN TEST groups must be clean: every used video camera=fixed, confidence=high,
    overlay=false, and the group has no link to consumed/reference footage. From eligible
    groups (seed 154): ~1/3 of groups with positives, ~1/4 of negative-only groups.
  * The test manifest is written once with a .sha256 freeze record BEFORE any training.
    Re-running keeps the frozen test (and pins its groups out of train/val) unless --refreeze.
Outputs:
  data/training/videos/tad_windows/<id>.mp4            2.0 s clips, max width 640
  data/training/tad-accident-reviewed.json             train/val manifest (edge.train_video)
  data/evaluation/road-accident-test.json (+ .sha256)  frozen accident test
  storage/training/tad-finalize.json                   summary
"""
import argparse
from collections import defaultdict
from datetime import datetime, timezone
import hashlib
import json
import random
from pathlib import Path

import cv2

ROOT = Path(__file__).resolve().parents[2]
WORK = ROOT / 'work/tad_accident'
OUT = ROOT / 'data/training/videos/tad_windows'
TEST = ROOT / 'data/evaluation/road-accident-test.json'
TRAINVAL = ROOT / 'data/training/tad-accident-reviewed.json'
SEED = 154
CLIP = 2.0
WINDOW = (0.05, 1.85)
MAX_WIDTH = 640
MAX_POS, MAX_NEG_ACC, MAX_NEG_NORMAL = 4, 3, 4


def sha256(path):
    with open(path, 'rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def starts(ranges, limit):
    """Up to `limit` window starts spread evenly over the ranges (each window fully inside)."""
    slots = []
    for a, b in ranges:
        t = a
        while t + CLIP <= b + 1e-6:
            slots.append(round(t, 2))
            t += CLIP
    if len(slots) <= limit:
        return slots
    step = len(slots) / limit
    return [slots[int(i * step)] for i in range(limit)]


def cut(source, rows):
    """rows: list of (start_seconds, ident). Writes missing clips; returns {ident: path}."""
    todo = [(s, i) for s, i in rows if not (OUT / f'{i}.mp4').exists()]
    done = {i: OUT / f'{i}.mp4' for s, i in rows if (OUT / f'{i}.mp4').exists()}
    if not todo:
        return done
    cap = cv2.VideoCapture(str(source))
    fps = cap.get(cv2.CAP_PROP_FPS)
    want = {i: (int(round(s * fps)), int(round((s + CLIP) * fps))) for s, i in todo}
    frames, index, last = defaultdict(list), 0, max(e for _, e in want.values())
    while index < last:
        ok, frame = cap.read()
        if not ok:
            break
        hits = [i for i, (a, e) in want.items() if a <= index < e]
        if hits:
            h, w = frame.shape[:2]
            small = cv2.resize(frame, (MAX_WIDTH, int(h * MAX_WIDTH / w) // 2 * 2), interpolation=cv2.INTER_AREA) if w > MAX_WIDTH else frame
            for i in hits:
                frames[i].append(small)
        index += 1
    cap.release()
    for i, (a, e) in want.items():
        clip = frames.get(i, [])
        if len(clip) < e - a - 1:
            continue  # source ended early; window dropped
        h, w = clip[0].shape[:2]
        writer = cv2.VideoWriter(str(OUT / f'{i}.mp4'), cv2.VideoWriter_fourcc(*'mp4v'), fps, (w, h))
        for f in clip:
            writer.write(f)
        writer.release()
        done[i] = OUT / f'{i}.mp4'
    return done


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--refreeze', action='store_true')
    args = parser.parse_args()
    inventory = {i['id']: i for i in json.loads((WORK / 'inventory.json').read_text(encoding='utf-8'))['items']}
    review = json.loads((WORK / 'review_verdicts.json').read_text(encoding='utf-8'))
    verdicts = review['videos']

    # union-find over inventory groups + reviewer aliases
    parent = {}
    def find(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]; x = parent[x]
        return x
    def union(a, b):
        parent[find(a)] = find(b)
    for vid, item in inventory.items():
        union(vid, item['group'])
    for names in review.get('same_recording', []):
        for other in names[1:]:
            union(names[0], other)
    members = defaultdict(list)
    for vid in inventory:
        members[find(vid)].append(vid)
    group_of = {vid: 'tad-' + min(members[find(vid)]) for vid in inventory}
    tainted = {group_of[v] for v, i in inventory.items() if i['kind'] != 'tad'}

    planned = []  # (video, start, label)
    for vid, v in sorted(verdicts.items()):
        if v['verdict'] == 'exclude' or (v['verdict'] == 'normal' and v['confidence'] == 'low'):
            continue
        if v['verdict'] == 'accident':
            planned += [(vid, s, True) for s in starts(v['acc'], MAX_POS)]
            planned += [(vid, s, False) for s in starts(v['clr'], MAX_NEG_ACC)]
        else:
            planned += [(vid, s, False) for s in starts(v['clr'], MAX_NEG_NORMAL)]

    by_video = defaultdict(list)
    for vid, s, label in planned:
        by_video[vid].append((s, f'{vid}-{int(round(s * 100)):05d}', label))
    OUT.mkdir(parents=True, exist_ok=True)
    rows = []
    for n, (vid, items) in enumerate(sorted(by_video.items()), 1):
        paths = cut(ROOT / inventory[vid]['path'], [(s, i) for s, i, _ in items])
        for s, ident, label in items:
            if ident in paths:
                rows.append({'video': vid, 'start': s, 'id': ident, 'label': label, 'path': paths[ident]})
        if n % 50 == 0:
            print(f'cut {n}/{len(by_video)} videos', flush=True)

    used_groups = defaultdict(set)
    for r in rows:
        used_groups[group_of[r['video']]].add(r['video'])
    def clean(group):
        return group not in tainted and all(
            verdicts[v]['camera'] == 'fixed' and verdicts[v]['confidence'] == 'high' and not verdicts[v]['overlay']
            for v in used_groups[group])
    has_pos = {group_of[r['video']] for r in rows if r['label']}
    eligible = sorted(g for g in used_groups if clean(g))
    pos_groups = [g for g in eligible if g in has_pos]
    neg_groups = [g for g in eligible if g not in has_pos]
    rng = random.Random(SEED)
    rng.shuffle(pos_groups); rng.shuffle(neg_groups)
    test_groups = set(pos_groups[:round(len(pos_groups) / 3)] + neg_groups[:round(len(neg_groups) / 4)])
    if TEST.exists() and not args.refreeze:
        test_groups = {w['source_group'] for w in json.loads(TEST.read_text(encoding='utf-8'))['windows']}
    rest = sorted(g for g in used_groups if g not in test_groups)
    rng.shuffle(rest)
    val_groups = set(rest[:round(len(rest) * .15)])

    windows = []
    for r in sorted(rows, key=lambda r: r['id']):
        g = group_of[r['video']]
        v = verdicts[r['video']]
        split = 'test' if g in test_groups else 'val' if g in val_groups else 'train'
        windows.append({
            'id': r['id'], 'path': r['path'].relative_to(ROOT).as_posix(), 'source_sha256': sha256(r['path']),
            'source_group': g, 'split': split, 'start_seconds': WINDOW[0], 'end_seconds': WINDOW[1],
            'labels': {'accident': r['label']},
            'reviewer': review['reviewer'],
            'label_basis': (f"Window {r['start']:.2f}-{r['start'] + CLIP:.2f} s of {r['video']} inside reviewed "
                            f"{'acc' if r['label'] else 'clr'} range; {v['note']}"),
            'source_video': r['video'], 'source_window_seconds': [r['start'], round(r['start'] + CLIP, 2)],
            'camera': v['camera'], 'confidence': v['confidence'], 'overlay': v['overlay'],
            'origin': 'TAD benchmark (data/external/tad), receipt-verified'})

    common = {'schema_version': 1, 'classes': ['accident']}
    TRAINVAL.write_text(json.dumps({**common, 'windows': [w for w in windows if w['split'] in ('train', 'val')],
                                    'scope': 'Visually reviewed TAD windows (train/val). Test windows live only in '
                                             'data/evaluation/road-accident-test.json.'}, indent=2), encoding='utf-8')
    test = {**common, 'status': 'FROZEN road accident test (fixed CCTV, clearly visible, no overlays, no reused '
                                'footage). Never train, tune or select on it.',
            'frozen_at_utc': datetime.now(timezone.utc).isoformat(), 'seed': SEED,
            'windows': [w for w in windows if w['split'] == 'test']}
    if TEST.exists() and not args.refreeze:
        print(f'Frozen test already exists ({TEST}); left unchanged.')
    else:
        if TEST.exists():
            TEST.rename(TEST.with_name(f"road-accident-test.superseded-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}.json"))
        body = json.dumps(test, indent=2).encode('utf-8')
        TEST.write_bytes(body)
        TEST.with_suffix('.json.sha256').write_text(hashlib.sha256(body).hexdigest() + '  road-accident-test.json\n', encoding='utf-8')

    counts, groups = defaultdict(int), defaultdict(set)
    for w in windows:
        key = f"{w['split']}/{'accident' if w['labels']['accident'] else 'normal'}"
        counts[key] += 1; groups[key].add(w['source_group'])
    summary = {'windows': len(windows), 'counts': dict(sorted(counts.items())),
               'source_groups': {k: len(v) for k, v in sorted(groups.items())},
               'eligible_test_groups': len(eligible), 'test_groups': sorted(test_groups),
               'tainted_groups': len(tainted & set(used_groups)),
               'test_sha256': TEST.with_suffix('.json.sha256').read_text().split()[0] if TEST.exists() else None}
    (ROOT / 'storage/training/tad-finalize.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')
    print(json.dumps({k: summary[k] for k in ('windows', 'counts', 'source_groups', 'eligible_test_groups',
                                              'tainted_groups', 'test_sha256')}, indent=2))


if __name__ == '__main__':
    main()
