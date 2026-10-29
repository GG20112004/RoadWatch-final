"""Add the reviewed extra3 street windows to the fight training set (Claude, 20 Oct 2026).

Inputs: work/fight_extra3/pass2.json (window verdicts), pages/index.json (paths/hashes), the current fight set
data/training/fight-street.json, and the frozen fight test. Rules (fixed before training):
  * Only 'fight' (positive) and 'no_fight' (negative) windows; 'exclude' unused. Each window = the reviewed 2 s.
  * Any video fingerprint-linked to a frozen fight-test source is dropped (fresh dHash check against the 14 test
    recordings here, on top of Codex's screening).
  * Split by source video, 85% train / 15% val (seed 154); nothing to test. SCVD is train/val only by policy.
Outputs: data/training/videos/fight_extra3/*.mp4, data/training/fight-street-v2.json, storage/training/fight-v2.json
"""
import json
import random
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'work/new_footage'))
sys.path.insert(0, str(ROOT / 'work/tad_accident'))
from build_street_sets import cut, sha256  # noqa: E402
from inventory import probe, DUP_BITS, DUP_SHARE  # noqa: E402

OUT = ROOT / 'data/training/videos/fight_extra3'
SEED = 154


def hashes(path):
    info = probe(path)
    return np.array([int(h, 16) for h in info['hashes']], dtype=np.uint64) if info else None


def linked(a, b):
    x = a[:, None] ^ b[None, :]
    count = np.zeros(x.shape, dtype=np.uint8)
    for _ in range(64):
        count += (x & np.uint64(1)).astype(np.uint8); x = x >> np.uint64(1)
    return max((count.min(1) <= DUP_BITS).mean(), (count.min(0) <= DUP_BITS).mean()) >= DUP_SHARE


def main():
    verdicts = json.loads((ROOT / 'work/fight_extra3/pass2.json').read_text(encoding='utf-8'))
    pages = {r['id']: r for r in json.loads((ROOT / 'work/fight_extra3/pages/index.json').read_text(encoding='utf-8'))}
    base = json.loads((ROOT / 'data/training/fight-street.json').read_text(encoding='utf-8'))
    test = json.loads((ROOT / 'data/evaluation/road-fight-test.json').read_text(encoding='utf-8'))['windows']
    test_sources = sorted({w['origin']['video'] for w in test})
    test_hashes = [hashes(ROOT / p) for p in test_sources]
    keep = [w for w in verdicts['windows'].values() if w['verdict'] in ('fight', 'no_fight')]
    videos = sorted({w['video'] for w in keep})
    dropped = {}
    for v in videos:
        h = hashes(ROOT / pages[v]['path'])
        hit = [s for s, t in zip(test_sources, test_hashes) if h is not None and t is not None and linked(h, t)]
        if hit:
            dropped[v] = 'shares footage with frozen fight-test source ' + hit[0]
    videos = [v for v in videos if v not in dropped]
    rng = random.Random(SEED); order = videos[:]; rng.shuffle(order)
    val = set(order[:round(len(order) * .15)])
    rows = []
    for v in videos:
        wins = [w for w in keep if w['video'] == v]
        ids = [(w['start'], f"{v}-{int(round(w['start'] * 100)):05d}", w) for w in wins]
        made = cut(ROOT / pages[v]['path'], [(s, s + 2, i) for s, i, _ in ids], OUT)
        for s, i, w in ids:
            if i not in made:
                continue
            rows.append({'id': i, 'path': made[i].relative_to(ROOT).as_posix(), 'source_sha256': sha256(made[i]),
                         'source_group': 'extra3-' + v, 'split': 'val' if v in val else 'train',
                         'start_seconds': .05, 'end_seconds': 1.85, 'labels': {'fight': w['verdict'] == 'fight'},
                         'reviewer': verdicts['reviewer'],
                         'label_basis': f"Window {s:.2f}-{s + 2:.2f} s of {v}: {w['note']} (street scene, pass-1 + pass-2 visual review)",
                         'source_video': v, 'scene': 'street',
                         'origin': {'video': pages[v]['path'], 'video_sha256': pages[v]['sha256'], 'dataset': pages[v]['dataset']}})
    out = {**base, 'scope': base['scope'] + ' + reviewed extra3 street fights / calm street (work/fight_extra3/build.py)',
           'windows': base['windows'] + rows}
    (ROOT / 'data/training/fight-street-v2.json').write_text(json.dumps(out, indent=1), encoding='utf-8')
    count = lambda ws: {f"{s}/{'pos' if p else 'neg'}": sum(w['split'] == s and w['labels']['fight'] == p for w in ws)
                        for s in ('train', 'val') for p in (True, False)}
    summary = {'added': count(rows), 'total': count(out['windows']), 'videos': len(videos),
               'val_videos': sorted(val), 'dropped': dropped}
    (ROOT / 'storage/training/fight-v2.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    main()
