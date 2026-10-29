"""Stage 2 of the reviewed UCF fight set (Claude, 19 Oct 2026).

Inputs:
  work/ucf_fight/candidates.json        from cut_candidates.py (unlabelled)
  work/ucf_fight/review2_verdicts.json  Claude's visual review:
      {"windows": {"<id>": "fight" | "no_fight" | "exclude"},
       "scenes":  {"<source_id>": "street" | "non_street" | "unclear"},
       "reviewer": "...", "method": "..."}
Rules:
  * A fight window is used ONLY if its verdict is "fight" (visible violence).
  * A calm window is used as no-fight unless its verdict is "exclude"/"fight";
    calm windows in the TEST split must have an explicit "no_fight" verdict.
  * Split by source video, decided once (seed 154). Only "street" source videos can
    enter the test. Test = ~1/3 of street videos that have confirmed fights, plus ~1/4
    of street videos with only no-fight windows.
  * The test manifest is written once and frozen (SHA-256 file). Re-running refuses to
    overwrite a frozen test unless --refreeze is given (and then archives the old one).
Outputs:
  data/training/ucf-reviewed-windows.json
  data/training/scfd-ucf-reviewed.json        SCFD train/val + UCF train/val (for edge.train_video)
  data/evaluation/road-fight-test.json (+ .sha256)  frozen street-only road fight test
  storage/training/ucf-finalize.json          summary
"""
import argparse
from collections import defaultdict
from datetime import datetime, timezone
import hashlib
import json
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WORK = ROOT / 'work/ucf_fight'
TEST = ROOT / 'data/evaluation/road-fight-test.json'
SEED = 154
WINDOW = (0.05, 1.85)


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--refreeze', action='store_true')
    args = parser.parse_args()
    candidates = json.loads((WORK / 'candidates.json').read_text(encoding='utf-8'))['candidates']
    review = json.loads((WORK / 'review2_verdicts.json').read_text(encoding='utf-8'))
    verdicts, scenes = review['windows'], review['scenes']
    # The same original recording can appear under two UCF categories (e.g. Assault008 ==
    # Fighting044). Map every alias to one canonical group so it can never cross splits.
    alias = {}
    for names in review.get('same_recording', []):
        for name in names:
            alias[name] = sorted(names)[0]
    for c in candidates:
        c['source_group'] = alias.get(c['source_group'], c['source_group'])

    usable = []
    for c in candidates:
        verdict = verdicts.get(c['id'])
        if c['kind'] == 'fight_candidate':
            if verdict != 'fight':
                continue
            label, reviewed = True, True
        else:
            if verdict in ('exclude', 'fight'):
                continue
            label, reviewed = False, verdict == 'no_fight'
        usable.append({**c, 'label': label, 'reviewed': reviewed})

    by_source = defaultdict(list)   # keyed by canonical recording group
    group_scene = {}
    for row in usable:
        by_source[row['source_group']].append(row)
        sc = scenes.get(row['source_id'], 'unreviewed')
        # a group is street only if every member video was judged street
        group_scene[row['source_group']] = sc if group_scene.get(row['source_group'], sc) == sc else 'mixed'
    street = sorted(g for g in by_source if group_scene.get(g) == 'street')
    with_fight = [s for s in street if any(r['label'] for r in by_source[s])]
    only_calm = [s for s in street if s not in with_fight]
    rng = random.Random(SEED)
    rng.shuffle(with_fight); rng.shuffle(only_calm)
    test_sources = set(with_fight[:round(len(with_fight) / 3)] + only_calm[:round(len(only_calm) / 4)])
    if TEST.exists() and not args.refreeze:
        # A frozen test pins its source videos: they can never move into train/val.
        frozen = json.loads(TEST.read_text(encoding='utf-8'))['windows']
        test_sources = {w['source_group'] for w in frozen}
    rest = sorted(s for s in by_source if s not in test_sources)
    rng.shuffle(rest)
    val_sources = set(rest[:round(len(rest) * .15)])

    windows = []
    for source, rows in sorted(by_source.items()):
        split = 'test' if source in test_sources else 'val' if source in val_sources else 'train'
        for r in rows:
            if split == 'test' and not r['reviewed']:
                continue  # every test window must be explicitly reviewed
            windows.append({
                'id': r['id'], 'path': r['path'], 'source_sha256': r['clip_sha256'],
                'source_group': r['source_group'], 'split': split,
                'start_seconds': WINDOW[0], 'end_seconds': WINDOW[1],
                'labels': {'fight': r['label']},
                'reviewer': review.get('reviewer', 'Claude visual review') if r['reviewed'] else 'Caption-derived calm window (no violent/chase caption nearby); not frame-reviewed',
                'label_basis': f"Visual review of 4 frames; UCA caption: {r['caption']}" if r['reviewed'] else f"UCA caption: {r['caption']}",
                'scene': group_scene.get(source, 'unreviewed'), 'source_video': r['source_id'], 'origin': r['origin']})

    common = {'schema_version': 1, 'classes': ['fight']}
    (ROOT / 'data/training/ucf-reviewed-windows.json').write_text(json.dumps(
        {**common, 'windows': windows, 'review': {k: review.get(k) for k in ('reviewer', 'method')}}, indent=2), encoding='utf-8')
    scfd = json.loads((ROOT / 'data/training/scfd-fight-pilot.json').read_text(encoding='utf-8'))
    trainval = [w for w in scfd['windows'] if w['split'] in ('train', 'val')] + [w for w in windows if w['split'] in ('train', 'val')]
    (ROOT / 'data/training/scfd-ucf-reviewed.json').write_text(json.dumps(
        {**common, 'windows': trainval, 'scope': 'SCFD (train/val only) + visually reviewed UCF windows (train/val). '
         'UCF test windows live only in data/evaluation/road-fight-test.json.'}, indent=2), encoding='utf-8')

    test = {**common, 'status': 'FROZEN street-only road fight test. Never train, tune or select on it.',
            'frozen_at_utc': datetime.now(timezone.utc).isoformat(), 'seed': SEED,
            'windows': [w for w in windows if w['split'] == 'test']}
    body = json.dumps(test, indent=2).encode('utf-8')
    if TEST.exists() and not args.refreeze:
        print(f'Frozen test already exists ({TEST}); left unchanged. Use --refreeze to archive and rebuild.')
    else:
        if TEST.exists():
            TEST.rename(TEST.with_name(f"road-fight-test.superseded-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}.json"))
        TEST.parent.mkdir(parents=True, exist_ok=True)
        TEST.write_bytes(body)
        TEST.with_suffix('.json.sha256').write_text(sha256_bytes(body) + '  road-fight-test.json\n', encoding='utf-8')

    counts, groups = defaultdict(int), defaultdict(set)
    for w in windows:
        key = f"{w['split']}/{'fight' if w['labels']['fight'] else 'no-fight'}"
        counts[key] += 1; groups[key].add(w['source_group'])
    summary = {'windows': len(windows), 'counts': dict(sorted(counts.items())),
               'source_groups': {k: len(v) for k, v in sorted(groups.items())},
               'test_sources': sorted(test_sources), 'street_sources': len(street),
               'test_sha256': (TEST.with_suffix('.json.sha256').read_text().split()[0] if TEST.exists() else None)}
    (ROOT / 'storage/training/ucf-finalize.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    main()
