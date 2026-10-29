"""Compact review pages for Codex's new footage (Claude, 20 Oct 2026): 6 videos per image,
N timed frames each (accident: 12, UCF normal: 8). Uses Codex's index (sha-verified in dedup_new.py).
Output work/new_footage/pages/<kind>_NN.jpg + pages/<kind>_index.json"""
import json
import sys
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'work/tad_accident'))
from make_sheets import grab  # noqa: E402

kind = sys.argv[1]
src = {'accident': 'new_accident_timelines', 'normal': 'extra2_timelines'}[kind]
FR = 12 if kind == 'accident' else 8
TW = 1920 // FR
TH = int(TW * 9 / 16)
vids = [v for v in json.loads((ROOT / f'work/tad_review/{src}/index.json').read_text(encoding='utf-8'))['videos']
        if v.get('publisher_category_for_retrieval', 'x') != 'Abuse']
vids.sort(key=lambda v: v['video_id'])
out = ROOT / 'work/new_footage/pages'
out.mkdir(parents=True, exist_ok=True)
index = []
for page in range(0, len(vids), 6):
    chunk = vids[page:page + 6]
    canvas = np.full((len(chunk) * (TH + 22), FR * TW, 3), 30, np.uint8)
    for r, v in enumerate(chunk):
        end = v['frame_count'] / v['fps'] - 1 / v['fps']
        times = [round(float(t), 1) for t in np.linspace(0, end, FR)]
        y = r * (TH + 22)
        cv2.putText(canvas, f"{v['video_id']}  {v['duration_seconds']:.1f}s", (4, y + 16),
                    cv2.FONT_HERSHEY_SIMPLEX, .5, (255, 255, 255), 1, cv2.LINE_AA)
        for c, (t, f) in enumerate(grab(ROOT / v['path'], times)):
            if f is not None:
                canvas[y + 22:y + 22 + TH, c * TW:(c + 1) * TW] = cv2.resize(f, (TW, TH), interpolation=cv2.INTER_AREA)
            cv2.rectangle(canvas, (c * TW, y + 22), (c * TW + 44, y + 38), (0, 0, 0), -1)
            cv2.putText(canvas, f'{t:.1f}', (c * TW + 2, y + 35), cv2.FONT_HERSHEY_SIMPLEX, .42, (0, 255, 255), 1, cv2.LINE_AA)
        index.append({'page': page // 6, 'id': v['video_id'], 'path': v['path'], 'sha256': v['sha256'],
                      'times': times, 'duration': v['frame_count'] / v['fps']})
    cv2.imwrite(str(out / f'{kind}_{page // 6:02d}.jpg'), canvas, [cv2.IMWRITE_JPEG_QUALITY, 80])
    print(kind, page // 6, flush=True)
(out / f'{kind}_index.json').write_text(json.dumps(index, indent=1), encoding='utf-8')
