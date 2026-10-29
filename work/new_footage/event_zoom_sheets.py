"""Second-pass review sheets for ACCIDENT-benchmark videos excluded in the quick review (Claude, 20 Oct 2026).

The quick 12-frame pages missed crashes that are small or brief. The publisher metadata
(data/external/accident_benchmark_extra/raw/metadata-real.csv) gives the accident time and a normalized
event box. Rule fixed before review: only excluded videos whose event box is >= 10% of frame width are
re-reviewed (smaller crashes would be invisible at the model's 171 px input width).
Sheet per video: row 1 = full frame at t-1, t, t+1 with the publisher box drawn; row 2 = crops (box
enlarged 3x, at least 30% of frame width) at t-2, t-1, t, t+1, t+2, t+4. The publisher time/box only
tells the reviewer where to look; the verdict is still Claude's visual judgement.
Output work/new_footage/zoom/<video id>.jpg and zoom/index.json
"""
import csv
import json
import sys
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'work/tad_accident'))
from make_sheets import grab  # noqa: E402

OUT = ROOT / 'work/new_footage/zoom'
MIN_WIDTH = .10


def main():
    meta = {r['path'].split('/')[-1][:-4]: r for r in
            csv.DictReader(open(ROOT / 'data/external/accident_benchmark_extra/raw/metadata-real.csv', encoding='utf-8'))}
    review = json.loads((ROOT / 'work/new_footage/verdicts.json').read_text(encoding='utf-8'))['videos']
    pages = {r['id']: r for r in json.loads((ROOT / 'work/new_footage/pages/accident_index.json').read_text(encoding='utf-8'))}
    OUT.mkdir(parents=True, exist_ok=True)
    index = []
    for vid, rec in sorted(review.items()):
        if not vid.startswith('accident_benchmark_extra__') or rec['verdict'] != 'exclude':
            continue
        m = meta.get(vid.split('__', 1)[1])
        if not m or float(m['x2']) - float(m['x1']) < MIN_WIDTH:
            continue
        t, end = float(m['accident_time']), pages[vid]['duration'] - .05
        full_t = [max(0, t - 1), t, min(end, t + 1)]
        crop_t = [max(0, t - 2), max(0, t - 1), t, min(end, t + 1), min(end, t + 2), min(end, t + 4)]
        frames = dict(grab(ROOT / pages[vid]['path'], sorted(set(full_t + crop_t))))
        h, w = next(f for f in frames.values() if f is not None).shape[:2]
        x1, y1, x2, y2 = (float(m[k]) for k in ('x1', 'y1', 'x2', 'y2'))
        cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
        bw = max(.3, (x2 - x1) * 3); bh = bw * w / h * 9 / 16
        cx1, cx2 = max(0, cx - bw / 2), min(1, cx + bw / 2)
        cy1, cy2 = max(0, cy - bh / 2), min(1, cy + bh / 2)
        TW, TH = 640, 360
        canvas = np.full((30 + TH + 270 + 10, 1920, 3), 30, np.uint8)
        cv2.putText(canvas, f"{vid}  t={t:.2f}s  {m['type']}  {m['scene_layout']}  {m['day_time']}  q={m['quality']}",
                    (6, 21), cv2.FONT_HERSHEY_SIMPLEX, .6, (255, 255, 255), 1, cv2.LINE_AA)
        for c, tt in enumerate(full_t):
            f = frames.get(tt)
            if f is None:
                continue
            g = f.copy()
            cv2.rectangle(g, (int(x1 * w), int(y1 * h)), (int(x2 * w), int(y2 * h)), (0, 0, 255), max(2, w // 300))
            canvas[30:30 + TH, c * TW:(c + 1) * TW] = cv2.resize(g, (TW, TH), interpolation=cv2.INTER_AREA)
            cv2.putText(canvas, f'{tt:.2f}s full', (c * TW + 4, 50), cv2.FONT_HERSHEY_SIMPLEX, .55, (0, 255, 255), 1)
        for c, tt in enumerate(crop_t):
            f = frames.get(tt)
            if f is None:
                continue
            crop = f[int(cy1 * h):max(int(cy2 * h), int(cy1 * h) + 2), int(cx1 * w):max(int(cx2 * w), int(cx1 * w) + 2)]
            y0 = 30 + TH + 10
            canvas[y0:y0 + 270, c * 320:(c + 1) * 320] = cv2.resize(crop, (320, 270), interpolation=cv2.INTER_LINEAR)
            cv2.putText(canvas, f'{tt:.2f}s', (c * 320 + 4, y0 + 18), cv2.FONT_HERSHEY_SIMPLEX, .55, (0, 255, 255), 1)
        cv2.imwrite(str(OUT / f'{vid}.jpg'), canvas, [cv2.IMWRITE_JPEG_QUALITY, 82])
        index.append({'id': vid, 'accident_time': t, 'box_width': round(x2 - x1, 3), 'duration': pages[vid]['duration'],
                      'type': m['type'], 'layout': m['scene_layout']})
    (OUT / 'index.json').write_text(json.dumps(index, indent=1), encoding='utf-8')
    print(len(index), 'zoom sheets')


if __name__ == '__main__':
    main()
