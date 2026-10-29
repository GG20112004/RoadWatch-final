"""More normal-highway negatives for the accident model (Claude, 20 Oct 2026).

Why: on the traffic-camera test, v3's false alarms are mostly on normal highway clips. The reviewed TAD videos
(work/tad_accident/review_verdicts.json) have ~1,545 s of verified accident-free highway footage, but the
TAD set uses at most 4 windows per normal video and 3 per accident video's pre-crash stretch.

Rules (fixed before training):
  * Only TAD videos that ALREADY have windows in data/training/tad-accident-street-v3.json (so their group and
    split are known and they are not in any frozen test). Group and split are copied; nothing else changes.
  * Normal videos (high-confidence verdicts): up to 10 negative windows inside `clr` (was 4).
    Accident videos: up to 5 pre-crash windows inside `clr` (was 3). New ids only (existing windows kept).
  * 4 s causal context like the rest of the set (needs 2 s of history; no front-padding).
Output: data/training/tad-accident-street-v4.json, storage/training/street-v4.json
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'work/new_footage'))
from build_street_sets import OUT, cut, sha256, starts  # noqa: E402


def main():
    base = json.loads((ROOT / 'data/training/tad-accident-street-v3.json').read_text(encoding='utf-8'))
    review = json.loads((ROOT / 'work/tad_accident/review_verdicts.json').read_text(encoding='utf-8'))
    inventory = {i['id']: i for i in json.loads((ROOT / 'work/tad_accident/inventory.json').read_text(encoding='utf-8'))['items']}
    tests = [json.loads((ROOT / f'data/evaluation/{n}.json').read_text(encoding='utf-8'))['windows']
             for n in ('road-accident-test', 'road-accident-street-test')]
    test_groups = {w['source_group'] for t in tests for w in t}
    have, meta = set(w['id'] for w in base['windows']), {}
    for w in base['windows']:
        v = w.get('source_video')
        if v in review['videos'] and w['source_group'] not in test_groups:
            meta[v] = (w['source_group'], w['split'])
    rows = []
    for v, (group, split) in sorted(meta.items()):
        r = review['videos'][v]
        if r['verdict'] == 'normal' and r['confidence'] != 'high':
            continue
        limit = 10 if r['verdict'] == 'normal' else 5
        plan = [s for s in starts(r['clr'], limit, 2.0)]
        ids = [(s, f'{v}-{int(round(s * 100)):05d}') for s in plan]
        ids = [(s, i) for s, i in ids if i not in have and i + '-ctx4' not in have]
        if not ids:
            continue
        made = cut(ROOT / inventory[v]['path'], [(s - 2, s + 2, i) for s, i in ids], OUT / 'ctx4')
        for s, i in ids:
            if i in made:
                rows.append({'id': i, 'path': made[i].relative_to(ROOT).as_posix(), 'source_sha256': sha256(made[i]),
                             'source_group': group, 'split': split, 'start_seconds': .05, 'end_seconds': 3.85,
                             'labels': {'accident': False}, 'reviewer': review['reviewer'],
                             'label_basis': f"Window {s:.2f}-{s + 2:.2f} s of {v} inside reviewed clr range; {r['note']}"
                                            ' | input: 4 s causal context | extra highway negative (add_highway_negatives.py)',
                             'source_video': v, 'camera': r['camera'], 'confidence': r['confidence'], 'overlay': r['overlay'],
                             'origin': 'TAD benchmark (data/external/tad), receipt-verified'})
    out = {**base, 'scope': base['scope'] + ' + extra TAD highway negatives (add_highway_negatives.py)',
           'windows': base['windows'] + rows}
    (ROOT / 'data/training/tad-accident-street-v4.json').write_text(json.dumps(out, indent=1), encoding='utf-8')
    count = lambda ws: {f"{s}/{'pos' if p else 'neg'}": sum(w['split'] == s and w['labels']['accident'] == p for w in ws)
                        for s in ('train', 'val') for p in (True, False)}
    summary = {'added': count(rows), 'total': count(out['windows']), 'videos_extended': len({w['source_video'] for w in rows})}
    (ROOT / 'storage/training/street-v4.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    main()
