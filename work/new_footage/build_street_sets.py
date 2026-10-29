"""Street-negative training sets for the accident and fight models (Claude, 20 Oct 2026).

Inputs (reviewed, never edited here): work/new_footage/verdicts.json (Claude's quick high-confidence review
of Codex's new footage), work/new_footage/new_links.json (footage fingerprints vs existing data),
work/ucf_fight/candidates.json + review2_verdicts.json (reviewed UCF fight/no-fight windows),
data/training/tad-accident-context4.json and data/training/scfd-ucf-reviewed.json (existing train/val).

Rules (fixed before training):
  * Frozen tests are untouched. Any new or reused video that shares footage with, or is, a frozen-test source
    of EITHER test (road-accident-test, road-fight-test) is dropped from all training.
  * Recording groups: new videos linked by footage fingerprints or by the reviewer's same-camera notes are
    one group; a group linked to an existing train/val group inherits that group's split; remaining new groups
    are split 85/15 train/val (seed 154). Nothing goes to test.
  * Accident model (4 s causal context, like make_context4.py):
      + positives: new accident videos, 2 s label windows inside `acc` (<=4/video)
      + negatives: `clr` windows of new accident videos (<=2/video) and of new street normals (<=4/video);
        reviewed UCF fight windows (fights are not accidents) and reviewed UCF no-fight windows except
        RoadAccidents videos (their calm windows may show crash aftermath); UCF windows keep their fight split.
  * Fight model (2 s): + negatives from new street normals (<=4/video) and new accident videos' acc+clr windows
    (crashes are not fights; <=2/video).
Outputs: data/training/videos/street_sets/{ctx4,clip2}/*.mp4, data/training/tad-accident-street.json,
data/training/fight-street.json, storage/training/street-sets.json
"""
from collections import defaultdict
import hashlib
import json
import random
import re
from pathlib import Path

import cv2

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'data/training/videos/street_sets'
SEED, MAX_WIDTH = 154, 640


def sha256(p):
    with open(p, 'rb') as s:
        return hashlib.file_digest(s, 'sha256').hexdigest()


def starts(ranges, limit, need_history):
    """2 s window starts inside ranges, each with `need_history` s of video before it, spread evenly."""
    slots = []
    for a, b in ranges:
        t = max(a, need_history)
        while t + 2 <= b + 1e-6:
            slots.append(round(t, 2)); t += 2
    if len(slots) <= limit:
        return slots
    return [slots[int(i * len(slots) / limit)] for i in range(limit)]


def cut(source, rows, folder):
    """rows: [(start, end, ident)] in source seconds -> writes clips; returns {ident: path}."""
    folder.mkdir(parents=True, exist_ok=True)
    done = {i: folder / f'{i}.mp4' for _, _, i in rows if (folder / f'{i}.mp4').exists()}
    todo = [(a, b, i) for a, b, i in rows if i not in done]
    if not todo:
        return done
    cap = cv2.VideoCapture(str(source)); fps = cap.get(cv2.CAP_PROP_FPS)
    want = {i: (int(round(a * fps)), int(round(b * fps))) for a, b, i in todo}
    frames, index, last = {i: [] for i in want}, 0, max(e for _, e in want.values())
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
        clip = frames[i]
        if len(clip) < (e - a) - 1:
            continue
        h, w = clip[0].shape[:2]
        for _ in range(3):
            try:
                writer = cv2.VideoWriter(str(folder / f'{i}.mp4'), cv2.VideoWriter_fourcc(*'mp4v'), fps, (w, h))
                for f in clip:
                    writer.write(f.copy())
                writer.release(); break
            except cv2.error:
                writer.release(); (folder / f'{i}.mp4').unlink(missing_ok=True)
        else:
            continue
        cap2 = cv2.VideoCapture(str(folder / f'{i}.mp4'))
        n = cap2.get(cv2.CAP_PROP_FRAME_COUNT); cap2.release()
        if n < (e - a) - 1:  # truncated write (seen once before) -> drop
            (folder / f'{i}.mp4').unlink(missing_ok=True); continue
        done[i] = folder / f'{i}.mp4'
    return done


def main():
    verdicts = json.loads((ROOT / 'work/new_footage/verdicts.json').read_text(encoding='utf-8'))
    review = verdicts['videos']
    links = json.loads((ROOT / 'work/new_footage/new_links.json').read_text(encoding='utf-8'))
    index = {}
    for kind in ('accident', 'normal'):
        for row in json.loads((ROOT / f'work/new_footage/pages/{kind}_index.json').read_text(encoding='utf-8')):
            index[row['id']] = row
    acc_test = json.loads((ROOT / 'data/evaluation/road-accident-test.json').read_text(encoding='utf-8'))['windows']
    fight_test = json.loads((ROOT / 'data/evaluation/road-fight-test.json').read_text(encoding='utf-8'))['windows']
    acc4 = json.loads((ROOT / 'data/training/tad-accident-context4.json').read_text(encoding='utf-8'))
    fight = json.loads((ROOT / 'data/training/scfd-ucf-reviewed.json').read_text(encoding='utf-8'))
    test_videos = {'tad:' + w['source_video'] for w in acc_test} | {'tadgrp:' + w['source_group'] for w in acc_test}
    fight_test_ids = {'ucf-' + w['source_video'].replace('_x264', '') for w in fight_test}
    fight_test_ids |= {'ucf-' + g.replace('UCF-', '') for g in {w['source_group'] for w in fight_test}}
    # seafront aliases share one fight-test group
    fight_test_ids |= {'ucf-Normal_Videos075', 'ucf-Normal_Videos076', 'ucf-Normal_Videos077'}
    tad_split = {w['source_video']: w['split'] for w in acc4['windows']}
    tad_group = {w['source_video']: w['source_group'] for w in acc4['windows']}
    ucf_split = {'ucf-' + w['source_group'].replace('UCF-', ''): w['split'] for w in fight['windows'] if w['source_group'].startswith('UCF-')}

    kept = [v for v, r in review.items() if r['verdict'] != 'exclude']
    parent = {v: v for v in kept}
    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]; x = parent[x]
        return x
    inherited, dropped = defaultdict(set), {}
    for v in kept:
        for l in links.get(v, {}).get('links', []):
            other = l['existing']
            if other.startswith('new:'):
                if other[4:] in parent:
                    parent[find(v)] = find(other[4:])
            elif other in fight_test_ids or links[v]['frozen_test_links']:
                dropped[v] = f'shares footage with frozen-test source {other}'
            elif other.startswith('tad-') and other in tad_split:
                inherited[v].add(('tad', tad_group[other], tad_split[other]))
            elif other in ucf_split:
                inherited[v].add(('ucf', other, ucf_split[other]))
        for ref in re.findall(r'Normal_Videos_?\d+', review[v]['note']):
            other = f'ucf_crime_extra2__{ref}_x264'
            if other in parent:
                parent[find(v)] = find(other)
    groups = defaultdict(list)
    for v in kept:
        if v not in dropped:
            groups[find(v)].append(v)
    group_split = {}
    free = []
    for g, members in groups.items():
        splits = {s for m in members for _, _, s in inherited[m]}
        if 'test' in splits:
            for m in members: dropped[m] = 'linked to a test split'
        elif splits:
            group_split[g] = 'val' if 'val' in splits else 'train'
        else:
            free.append(g)
    rng = random.Random(SEED)
    free.sort(); rng.shuffle(free)
    for n, g in enumerate(free):
        group_split[g] = 'val' if n < round(len(free) * .15) else 'train'

    reviewer, method = verdicts['reviewer'], verdicts['method']
    acc_rows, fight_rows = [], []
    for g, members in sorted(groups.items()):
        if g not in group_split:
            continue
        split, gname = group_split[g], 'new-' + min(members)
        for v in sorted(members):
            if v in dropped:
                continue
            r, src = review[v], ROOT / index[v]['path']
            plans = []  # (start, accident_label, fight_label)
            if r['verdict'] == 'accident':
                plans += [(s, True, False) for s in starts(r['acc'], 4, 2.0)]
                plans += [(s, False, False) for s in starts(r['clr'], 2, 2.0)]
            else:
                plans += [(s, False, False) for s in starts(r['clr'], 4, 2.0)]
            ids = [(s, f'{v}-{int(round(s * 100)):06d}') for s, _, _ in plans]
            ctx = cut(src, [(s - 2, s + 2, i) for s, i in ids], OUT / 'ctx4')
            two = cut(src, [(s, s + 2, i) for s, i in ids], OUT / 'clip2')
            common = {'source_group': gname, 'split': split, 'reviewer': reviewer, 'source_video': v,
                      'origin': {'video': index[v]['path'], 'video_sha256': index[v]['sha256']}}
            fight_count = 0
            for (s, a_lab, _), (_, i) in zip(plans, ids):
                basis = f"Window {s:.2f}-{s + 2:.2f} s of {v} inside reviewed {'acc' if a_lab else 'clr'} range; {r['note']}"
                if i in ctx:
                    acc_rows.append({**common, 'id': i, 'path': ctx[i].relative_to(ROOT).as_posix(),
                                     'source_sha256': sha256(ctx[i]), 'start_seconds': .05, 'end_seconds': 3.85,
                                     'labels': {'accident': a_lab}, 'label_basis': basis + ' | input: 4 s causal context'})
                cap_ok = r['verdict'] != 'accident' or fight_count < 2
                if i in two and cap_ok:
                    fight_count += r['verdict'] == 'accident'
                    fight_rows.append({**common, 'id': i, 'path': two[i].relative_to(ROOT).as_posix(),
                                       'source_sha256': sha256(two[i]), 'start_seconds': .05, 'end_seconds': 1.85,
                                       'labels': {'fight': False}, 'label_basis': basis + ' | not a fight'})

    # reviewed UCF windows as accident negatives (4 s context recut from the original), fight split kept
    cand = {c['id']: c for c in json.loads((ROOT / 'work/ucf_fight/candidates.json').read_text(encoding='utf-8'))['candidates']}
    ucf_rows = 0
    by_source = defaultdict(list)
    for w in fight['windows']:
        if w['id'] not in cand or w['source_group'].startswith('scfd'):
            continue
        c = cand[w['id']]
        gid = 'ucf-' + w['source_group'].replace('UCF-', '')
        if gid in fight_test_ids or 'RoadAccidents' in c['category'] or c['origin']['start_seconds'] < 2:
            continue
        by_source[c['origin']['video']].append((c, w))
    for video, rows in sorted(by_source.items()):
        ids = [(c['origin']['start_seconds'], w['id']) for c, w in rows]
        ctx = cut(ROOT / video, [(s - 2, s + 2, i) for s, i in ids], OUT / 'ctx4')
        for c, w in rows:
            if w['id'] not in ctx:
                continue
            acc_rows.append({'id': w['id'] + '-ctx4', 'path': ctx[w['id']].relative_to(ROOT).as_posix(),
                             'source_sha256': sha256(ctx[w['id']]), 'source_group': w['source_group'], 'split': w['split'],
                             'start_seconds': .05, 'end_seconds': 3.85, 'labels': {'accident': False},
                             'reviewer': w['reviewer'], 'source_video': w.get('source_video'),
                             'label_basis': f"Reviewed UCF {'fight' if w['labels']['fight'] else 'no-fight'} window (not an accident); "
                                            + w['label_basis'] + ' | input: 4 s causal context'})
            ucf_rows += 1

    acc_manifest = {**acc4, 'scope': acc4['scope'] + ' + street negatives/positives (build_street_sets.py)',
                    'windows': acc4['windows'] + acc_rows}
    fight_manifest = {**fight, 'scope': fight['scope'] + ' + street negatives (build_street_sets.py)',
                      'windows': fight['windows'] + fight_rows}
    (ROOT / 'data/training/tad-accident-street.json').write_text(json.dumps(acc_manifest, indent=1), encoding='utf-8')
    (ROOT / 'data/training/fight-street.json').write_text(json.dumps(fight_manifest, indent=1), encoding='utf-8')
    def count(rows, key):
        c = defaultdict(int)
        for w in rows:
            c[f"{w['split']}/{'pos' if w['labels'][key] else 'neg'}"] += 1
        return dict(sorted(c.items()))
    summary = {'accident_added': count(acc_rows, 'accident'), 'accident_from_reviewed_ucf': ucf_rows,
               'accident_total': count(acc_manifest['windows'], 'accident'),
               'fight_added': count(fight_rows, 'fight'), 'fight_total': count(fight_manifest['windows'], 'fight'),
               'new_groups': len(groups), 'new_val_groups': sum(s == 'val' for s in group_split.values()),
               'dropped_for_test_links': dropped}
    (ROOT / 'storage/training/street-sets.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    main()
