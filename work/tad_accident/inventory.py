"""Stage 0 of the TAD accident set (Claude, 19 Oct 2026): inventory + duplicate/scene grouping.

For every TAD video (verified against data/external/tad/extraction-receipt.json) and every
reference video that is already consumed or overlap-risky (accident gallery, Udith sample,
road demo accident pair, traffic review clips, UCF RoadAccidents, ACCIDENT benchmark subset):
  * metadata: fps, frames, duration, size
  * 16 evenly spaced frames -> 64-bit difference hashes (footage duplicates)
  * median of those frames at 32x18 grey -> background signature (same camera / scene)
Pairs are linked when either test fires; union-find gives recording groups so the same
footage or the same fixed camera can never cross train/val/test. Linked pairs are listed for
visual confirmation. Nothing is labelled here.
Writes work/tad_accident/inventory.json
"""
import hashlib
import json
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'work/tad_accident/inventory.json'
FRAMES = 16
DUP_BITS = 8        # Hamming distance for "same frame"
DUP_SHARE = .35     # share of frames of the shorter video that must match
SCENE_CORR = .93    # background-signature correlation for "same camera view"


def sha256(path):
    with open(path, 'rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def probe(path):
    cap = cv2.VideoCapture(str(path))
    try:
        fps, total = cap.get(cv2.CAP_PROP_FPS), int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        w, h = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        if not cap.isOpened() or fps <= 0 or total <= 0:
            return None
        targets = set(np.linspace(0, total - 1, FRAMES).astype(int).tolist())
        grabbed, index = [], 0
        while len(grabbed) < len(targets):
            ok, frame = cap.read()
            if not ok:
                break
            if index in targets:
                grabbed.append(frame)
            index += 1
        if len(grabbed) < 4:
            return None
        hashes, small = [], []
        for frame in grabbed:
            grey = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            d = cv2.resize(grey, (9, 8), interpolation=cv2.INTER_AREA)
            bits = (d[:, 1:] > d[:, :-1]).flatten()
            hashes.append(int(''.join('1' if b else '0' for b in bits), 2))
            small.append(cv2.resize(grey, (32, 18), interpolation=cv2.INTER_AREA).astype(np.float32))
        background = np.median(np.stack(small), axis=0).flatten()
        return {'fps': fps, 'frames': total, 'decoded_frames': index, 'duration': total / fps,
                'width': w, 'height': h, 'hashes': [f'{x:016x}' for x in hashes],
                'background': [round(float(v), 1) for v in background]}
    finally:
        cap.release()


def references():
    refs = [('consumed', p) for p in sorted((ROOT / 'data/evaluation').glob('accident-gallery-*.mp4'))]
    refs += [('consumed', ROOT / 'data/source/accident_sample.mp4')]
    refs += [('consumed', p) for p in sorted((ROOT / 'data/road_demo/clips/accident').glob('*.mp4'))]
    refs += [('consumed', p) for p in sorted((ROOT / 'data/evaluation').glob('traffic-review-*.mp4'))]
    for folder in ('ucf_crime', 'ucf_crime_extra'):
        refs += [('ucf_roadaccidents', p) for p in sorted((ROOT / f'data/external/{folder}').rglob('RoadAccidents*.mp4'))]
    refs += [('accident_benchmark', p) for p in sorted((ROOT / 'data/external/accident_benchmark_subset').rglob('*.mp4'))]
    return refs


def main():
    receipt = json.loads((ROOT / 'data/external/tad/extraction-receipt.json').read_text(encoding='utf-8'))
    items = []
    for entry in receipt['files']:
        if not entry['path'].endswith('.mp4'):
            continue
        path = ROOT / entry['path']
        digest = sha256(path)
        if digest != entry['sha256'] or path.stat().st_size != entry['bytes']:
            raise SystemExit(f'Receipt mismatch: {entry["path"]}')
        parts = entry['path'].split('/')
        split, folder = parts[-3], parts[-2]
        items.append({'id': f'tad-{split}-{"accident" if folder.startswith("accident") else "normal"}-{Path(path).stem}',
                      'kind': 'tad', 'path': entry['path'], 'sha256': digest,
                      'publisher_split': split, 'folder_label': 'accident' if folder.startswith('accident') else 'normal'})
    for kind, path in references():
        rel = path.relative_to(ROOT).as_posix()
        items.append({'id': f'ref-{kind}-{path.stem}', 'kind': kind, 'path': rel, 'sha256': sha256(path)})
    print(f'{sum(i["kind"] == "tad" for i in items)} TAD videos, {sum(i["kind"] != "tad" for i in items)} reference videos')
    for n, item in enumerate(items, 1):
        info = probe(ROOT / item['path'])
        item.update(info or {'unreadable': True})
        if n % 50 == 0:
            print(f'probed {n}/{len(items)}', flush=True)
    good = [i for i in items if not i.get('unreadable')]
    # exact duplicates
    by_hash = {}
    for i in good:
        by_hash.setdefault(i['sha256'], []).append(i['id'])
    links = []
    for ids in by_hash.values():
        for other in ids[1:]:
            links.append((ids[0], other, 'identical bytes', 1.0))
    # footage duplicates via frame hashes
    H = [np.array([int(h, 16) for h in i['hashes']], dtype=np.uint64) for i in good]
    def popcount(x):
        x = x.copy(); c = np.zeros(x.shape, dtype=np.uint8)
        for _ in range(64):
            c += (x & np.uint64(1)).astype(np.uint8); x >>= np.uint64(1)
        return c
    B = np.stack([np.array(i['background'], dtype=np.float32) for i in good])
    B = (B - B.mean(1, keepdims=True)) / (B.std(1, keepdims=True) + 1e-6)
    corr = B @ B.T / B.shape[1]
    for a in range(len(good)):
        for b in range(a + 1, len(good)):
            if good[a]['kind'] != 'tad' and good[b]['kind'] != 'tad':
                continue
            dist = popcount(H[a][:, None] ^ H[b][None, :])
            share = max((dist.min(1) <= DUP_BITS).mean(), (dist.min(0) <= DUP_BITS).mean())
            if share >= DUP_SHARE:
                links.append((good[a]['id'], good[b]['id'], 'shared footage frames', round(float(share), 3)))
            elif corr[a, b] >= SCENE_CORR:
                links.append((good[a]['id'], good[b]['id'], 'same camera background', round(float(corr[a, b]), 3)))
    parent = {i['id']: i['id'] for i in items}
    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]; x = parent[x]
        return x
    for a, b, *_ in links:
        parent[find(a)] = find(b)
    groups = {}
    for i in items:
        groups.setdefault(find(i['id']), []).append(i['id'])
    for i in items:
        members = sorted(groups[find(i['id'])])
        i['group'] = 'tadgrp-' + members[0]
        i['group_members'] = members
        i.pop('background', None)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({'items': items, 'links': [dict(zip(('a', 'b', 'reason', 'score'), l)) for l in links],
                               'settings': {'frames': FRAMES, 'dup_bits': DUP_BITS, 'dup_share': DUP_SHARE,
                                            'scene_corr': SCENE_CORR}}, indent=1), encoding='utf-8')
    tad = [i for i in items if i['kind'] == 'tad']
    multi = [g for g in groups.values() if len(g) > 1]
    print(f'links {len(links)}; multi-member groups {len(multi)}; TAD unreadable {sum(bool(i.get("unreadable")) for i in tad)}')
    tainted = sorted({i['id'] for i in tad if any(not m.startswith('tad-') for m in i['group_members'])})
    print(f'TAD videos linked to a reference/consumed video: {len(tainted)}')


if __name__ == '__main__':
    main()
