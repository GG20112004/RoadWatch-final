"""Possible-weapon detector data (Claude, 21 Oct 2026). Experimental; never alarms.

Source: data/external/weapon_us_mock_attack (University of Seville mock-attack CCTV, CC BY-NC 4.0, cite authors),
ACCEPTED receipt only (5,134 of 5,149; the 15 withheld images are skipped). Every image is re-hashed against the receipt.
Not used: weapon_dangerous_items (all withheld, image rights unresolved), weapon_simuletic (class 1 merges gun and
knife; synthetic), weapon_yolo26n_research (third-party checkpoint; not part of this task).

Rules (fixed before training):
  * Classes: 0 handgun, 1 knife (publisher Handgun / Knife). Images containing any Short_rifle box are dropped
    entirely: an unlabelled rifle must not be taught as background, and rifles are out of scope.
  * Split by CAMERA, so validation measures a camera the model never saw: val = every Cam1 image; train = Cam5 + Cam7.
    Only three cameras exist, so there is no separate frozen test; Codex's three SCVD videos are a qualitative check only.
  * Frames with no boxes are kept as negatives, at most 1 per 4 empty frames per recording in train (seed 154; Cam7 has
    3,077 near-identical empty frames), all of them in val. Empty XML is the publisher's label, not a verified absence.
Output: data/training/weapon_yolo/{images,labels}/{train,val}/, data/training/weapon_yolo/data.yaml, manifest.json
"""
import hashlib
import json
import random
import re
import shutil
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / 'data/external/weapon_us_mock_attack'
OUT = ROOT / 'data/training/weapon_yolo'
CLASSES = {'Handgun': 0, 'Knife': 1}
SEED, EMPTY_KEEP = 154, .25


def sha256(path):
    with open(path, 'rb') as s:
        return hashlib.file_digest(s, 'sha256').hexdigest()


def main():
    if OUT.exists():
        raise SystemExit(f'{OUT} exists; remove it deliberately before rebuilding.')
    accepted = json.loads((SRC / 'accepted-receipt.json').read_text(encoding='utf-8'))['files']
    rng = random.Random(SEED)
    rows, stats = [], defaultdict(Counter)
    for f in sorted(accepted, key=lambda f: f['path']):
        img = ROOT / f['path']
        if sha256(img) != f['sha256']:
            raise SystemExit('hash mismatch ' + f['path'])
        root = ET.parse(img.with_suffix('.xml')).getroot()
        w, h = float(f['image_width']), float(f['image_height'])
        boxes, rifle = [], False
        for o in root.iter('object'):
            name = o.find('name').text
            if name == 'Short_rifle':
                rifle = True
                continue
            b = o.find('bndbox')
            x1, y1, x2, y2 = (float(b.find(k).text) for k in ('xmin', 'ymin', 'xmax', 'ymax'))
            x1, x2 = max(0, min(x1, x2)), min(w, max(x1, x2)); y1, y2 = max(0, min(y1, y2)), min(h, max(y1, y2))
            if x2 - x1 < 2 or y2 - y1 < 2:
                continue
            boxes.append((CLASSES[name], (x1 + x2) / 2 / w, (y1 + y2) / 2 / h, (x2 - x1) / w, (y2 - y1) / h))
        name = img.stem
        camera = name.split('-')[0]
        recording = re.sub(r'_Segment_\d+.*$', '', re.sub(r'_frame_\d+$', '', name))
        split = 'val' if camera == 'Cam1' else 'train'
        key = f'{split}/{camera}'
        if rifle:
            stats[key]['dropped_rifle_images'] += 1
            continue
        if not boxes and split == 'train' and rng.random() >= EMPTY_KEEP:
            stats[key]['skipped_empty'] += 1
            continue
        rows.append({'image': f['path'], 'sha256': f['sha256'], 'split': split, 'camera': camera, 'recording': recording,
                     'boxes': boxes})
        stats[key]['images'] += 1
        stats[key]['empty_images'] += not boxes
        for c, *_ in boxes:
            stats[key]['handgun' if c == 0 else 'knife'] += 1
    for r in rows:
        for sub in ('images', 'labels'):
            (OUT / sub / r['split']).mkdir(parents=True, exist_ok=True)
        stem = Path(r['image']).stem
        shutil.copy2(ROOT / r['image'], OUT / 'images' / r['split'] / f'{stem}.jpg')
        (OUT / 'labels' / r['split'] / f'{stem}.txt').write_text(
            ''.join(f'{c} {x:.6f} {y:.6f} {bw:.6f} {bh:.6f}\n' for c, x, y, bw, bh in r['boxes']), encoding='utf-8')
    (OUT / 'data.yaml').write_text(
        f"path: {OUT.as_posix()}\ntrain: images/train\nval: images/val\nnames:\n  0: handgun\n  1: knife\n", encoding='utf-8')
    manifest = {'source': 'data/external/weapon_us_mock_attack (accepted receipt only)', 'classes': ['handgun', 'knife'],
                'rules': __doc__, 'seed': SEED, 'stats': {k: dict(v) for k, v in sorted(stats.items())}, 'rows': rows}
    (OUT / 'manifest.json').write_text(json.dumps(manifest, indent=1), encoding='utf-8')
    print(json.dumps(manifest['stats'], indent=2))


if __name__ == '__main__':
    main()
