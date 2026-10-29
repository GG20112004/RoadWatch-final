"""Freeze a STREET accident test from the new reviewed footage, before any model trains without it
(Claude, 20 Oct 2026).

Why: the traffic-camera accident test cannot measure false alarms on pedestrian street scenes. The new
reviewed footage (work/new_footage/verdicts.json) has street-junction accidents and UCF street normals.
The street-trained run 20261020T085434862308Z saw these clips, so it is NOT eligible for this test; a new
candidate is trained after this freeze without any test group.

Rules (fixed before freezing; seed 154):
  * Uses the windows already cut by build_street_sets.py (4 s causal context; same ids/labels) for videos
    reviewed as accident or normal.
  * A recording group (as built in tad-accident-street.json) is eligible only if every member video
    (a) has no fingerprint link to existing footage (TAD, references, UCF used anywhere), and
    (b) has no overlay/watermark/logo/border/badge/text/edited note.
  * Test = 1/2 of eligible accident groups + 1/4 of eligible normal groups. All windows of a test group go
    to the test (accident positives and pre-crash negatives). Everything else stays train/val.
  * Writes data/evaluation/road-accident-street-test.json + .sha256 once; refuses to overwrite.
  * Writes data/training/tad-accident-street-v2.json = tad-accident-street.json minus every window whose
    source group is in the test.
"""
from datetime import datetime, timezone
import hashlib
import json
import random
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TEST = ROOT / 'data/evaluation/road-accident-street-test.json'
SEED = 154
OVERLAY = re.compile(r'watermark|overlay|logo|border|badge|text|edited', re.I)


def main():
    if TEST.exists():
        raise SystemExit('Street accident test already frozen; refusing to overwrite.')
    review = json.loads((ROOT / 'work/new_footage/verdicts.json').read_text(encoding='utf-8'))['videos']
    links = json.loads((ROOT / 'work/new_footage/new_links.json').read_text(encoding='utf-8'))
    manifest = json.loads((ROOT / 'data/training/tad-accident-street.json').read_text(encoding='utf-8'))
    members, kind_of = {}, {}
    for w in manifest['windows']:
        v = w.get('source_video')
        if v in review:
            members.setdefault(w['source_group'], set()).add(v)
            kind_of[w['source_group']] = 'accident' if any(review[m]['verdict'] == 'accident' for m in members[w['source_group']]) else 'normal'

    def eligible(group):
        return all(not any(not l['existing'].startswith('new:') for l in links[v]['links'])
                   and not OVERLAY.search(review[v]['note']) for v in members[group])

    rng = random.Random(SEED)
    chosen = []
    for kind, share in (('accident', 2), ('normal', 4)):
        pool = sorted(g for g in members if kind_of[g] == kind and eligible(g))
        rng.shuffle(pool)
        chosen += pool[:round(len(pool) / share)]
    test_groups = set(chosen)
    windows = [{**w, 'split': 'test'} for w in manifest['windows'] if w['source_group'] in test_groups]
    test = {'schema_version': 1, 'classes': ['accident'],
            'status': 'FROZEN street accident test (new reviewed street footage; no fingerprint links to any '
                      'other data; no overlays). Never train, tune or select on it.',
            'frozen_at_utc': datetime.now(timezone.utc).isoformat(), 'seed': SEED,
            'input': '4 s causal context ending at each labelled 2 s window (same as road-accident-test.context4.json)',
            'ineligible_models': ['20261020T085434862308Z (trained on these clips)'],
            'windows': windows}
    body = json.dumps(test, indent=2).encode('utf-8')
    TEST.write_bytes(body)
    TEST.with_suffix('.json.sha256').write_text(hashlib.sha256(body).hexdigest() + f'  {TEST.name}\n', encoding='utf-8')
    v2 = {**manifest, 'scope': manifest['scope'] + ' minus road-accident-street-test groups (freeze_street_test.py)',
          'windows': [w for w in manifest['windows'] if w['source_group'] not in test_groups]}
    (ROOT / 'data/training/tad-accident-street-v2.json').write_text(json.dumps(v2, indent=1), encoding='utf-8')
    pos = sum(w['labels']['accident'] for w in windows)
    summary = {'test_windows': len(windows), 'accident': pos, 'normal': len(windows) - pos,
               'test_groups': len(test_groups),
               'accident_groups': sum(kind_of[g] == 'accident' for g in test_groups),
               'normal_groups': sum(kind_of[g] == 'normal' for g in test_groups),
               'test_videos': sorted({w['source_video'] for w in windows}),
               'sha256': hashlib.sha256(body).hexdigest(),
               'trainval_v2': {s: sum(w['split'] == s for w in v2['windows']) for s in ('train', 'val')}}
    (ROOT / 'storage/training/street-test-freeze.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')
    print(json.dumps({k: v for k, v in summary.items() if k != 'test_videos'}, indent=2))


if __name__ == '__main__':
    main()
