"""Leakage check for Codex's new footage (Claude, 20 Oct 2026).

Fingerprints every video in work/tad_review/{new_accident_timelines,extra2_timelines}/index.json
(sha256 verified against the index) with the same 16-frame dHash as work/tad_accident/inventory.py and
compares it with: every TAD video + reference clip in work/tad_accident/inventory.json, and every UCF
source video already used by the fight pipeline (data/external/ucf_crime*, incl. frozen fight-test
sources). A link = identical bytes or >=35% of frames within 8 bits. Output new_links.json with, per new
video, the existing items it shares footage with and whether any of them belongs to a FROZEN TEST group.
"""
import hashlib, json, sys
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'work/tad_accident'))
from inventory import probe, DUP_BITS, DUP_SHARE  # noqa: E402

OUT = ROOT / 'work/new_footage/new_links.json'


def sha256(p):
    with open(p, 'rb') as s:
        return hashlib.file_digest(s, 'sha256').hexdigest()


def main():
    new = []
    for name in ('new_accident_timelines', 'extra2_timelines'):
        for v in json.loads((ROOT / f'work/tad_review/{name}/index.json').read_text(encoding='utf-8'))['videos']:
            if v.get('publisher_category_for_retrieval') == 'Abuse':
                continue  # not reviewed this round (mostly indoor)
            if sha256(ROOT / v['path']) != v['sha256']:
                raise SystemExit(f'hash mismatch {v["path"]}')
            new.append({'id': v['video_id'], 'path': v['path']})
    inv = json.loads((ROOT / 'work/tad_accident/inventory.json').read_text(encoding='utf-8'))['items']
    existing = [{'id': i['id'], 'hashes': i['hashes'], 'group': i['group']} for i in inv if i.get('hashes')]
    tad_test = {w['source_group'] for w in json.loads((ROOT / 'data/evaluation/road-accident-test.json').read_text(encoding='utf-8'))['windows']}
    fight_test = {w['source_video'] for w in json.loads((ROOT / 'data/evaluation/road-fight-test.json').read_text(encoding='utf-8'))['windows']}
    tad_group_of = {}
    for w in json.loads((ROOT / 'data/training/tad-accident-reviewed.json').read_text(encoding='utf-8'))['windows'] + \
             json.loads((ROOT / 'data/evaluation/road-accident-test.json').read_text(encoding='utf-8'))['windows']:
        tad_group_of[w['source_video']] = w['source_group']
    for folder in ('ucf_crime', 'ucf_crime_extra'):
        for p in sorted((ROOT / f'data/external/{folder}').rglob('*_x264.mp4')):
            info = probe(p)
            if info:
                existing.append({'id': 'ucf-' + p.stem.replace('_x264', ''), 'hashes': info['hashes'], 'group': None})
    print(len(new), 'new videos;', len(existing), 'existing', flush=True)
    E = [np.array([int(h, 16) for h in e['hashes']], dtype=np.uint64) for e in existing]
    def pop(x):
        c = np.zeros(x.shape, dtype=np.uint8)
        for _ in range(64):
            c += (x & np.uint64(1)).astype(np.uint8); x = x >> np.uint64(1)
        return c
    result, newh = {}, []
    for n, v in enumerate(new, 1):
        info = probe(ROOT / v['path'])
        h = np.array([int(x, 16) for x in info['hashes']], dtype=np.uint64) if info else None
        newh.append(h)
        links = []
        if h is not None:
            for e, eh in zip(existing, E):
                d = pop(h[:, None] ^ eh[None, :])
                share = max((d.min(1) <= DUP_BITS).mean(), (d.min(0) <= DUP_BITS).mean())
                if share >= DUP_SHARE:
                    links.append({'existing': e['id'], 'share': round(float(share), 3)})
        test = []
        for l in links:
            g = tad_group_of.get(l['existing'])
            if g in tad_test: test.append('accident-test:' + g)
            if l['existing'].replace('ucf-', 'UCF-') in fight_test or l['existing'][4:] in {s.replace('UCF-', '') for s in fight_test}:
                test.append('fight-test:' + l['existing'])
        result[v['id']] = {'path': v['path'], 'readable': info is not None, 'links': links,
                           'existing_tad_groups': sorted({tad_group_of[l['existing']] for l in links if l['existing'] in tad_group_of}),
                           'frozen_test_links': sorted(set(test))}
        if n % 50 == 0:
            print(f'{n}/{len(new)}', flush=True)
    # links among new videos themselves
    for i in range(len(new)):
        for j in range(i + 1, len(new)):
            if newh[i] is None or newh[j] is None: continue
            d = pop(newh[i][:, None] ^ newh[j][None, :])
            share = max((d.min(1) <= DUP_BITS).mean(), (d.min(0) <= DUP_BITS).mean())
            if share >= DUP_SHARE:
                result[new[i]['id']]['links'].append({'existing': 'new:' + new[j]['id'], 'share': round(float(share), 3)})
                result[new[j]['id']]['links'].append({'existing': 'new:' + new[i]['id'], 'share': round(float(share), 3)})
    OUT.write_text(json.dumps(result, indent=1), encoding='utf-8')
    print('linked', sum(bool(r['links']) for r in result.values()), 'frozen-test links', sum(bool(r['frozen_test_links']) for r in result.values()))


if __name__ == '__main__':
    main()
