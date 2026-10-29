"""Compact review of TAD 'normal' videos (Claude, 19 Oct 2026): 6 videos per image, 8 timed
frames each (evenly over the video), so every normal clip is checked for crashes, aftermath and
camera type. Uses the same inventory; output work/tad_accident/review/normal_overview/NN.jpg."""
import json
from pathlib import Path
import cv2
import numpy as np
from make_sheets import grab, ROOT, WORK

ROWS_PER, FR, TW, TH = 6, 8, 240, 135
items = sorted((i for i in json.loads((WORK / 'inventory.json').read_text(encoding='utf-8'))['items']
                if i['kind'] == 'tad' and i['publisher_split'] == 'train' and i['folder_label'] == 'normal'),
               key=lambda i: i['id'])
out = WORK / 'review/normal_overview'; out.mkdir(parents=True, exist_ok=True)
index = []
for page in range(0, len(items), ROWS_PER):
    chunk = items[page:page + ROWS_PER]
    canvas = np.full((len(chunk) * (TH + 22), FR * TW, 3), 30, np.uint8)
    for r, item in enumerate(chunk):
        end = item['frames'] / item['fps'] - 1 / item['fps']
        times = [round(t, 2) for t in np.linspace(0, end, FR)]
        y = r * (TH + 22)
        cv2.putText(canvas, f"{item['id']}  {item['duration']:.1f}s  group {item['group']}", (4, y + 16),
                    cv2.FONT_HERSHEY_SIMPLEX, .5, (255, 255, 255), 1, cv2.LINE_AA)
        for c, (t, f) in enumerate(grab(ROOT / item['path'], times)):
            if f is not None:
                canvas[y + 22:y + 22 + TH, c * TW:(c + 1) * TW] = cv2.resize(f, (TW, TH), interpolation=cv2.INTER_AREA)
            cv2.putText(canvas, f'{t:.1f}s', (c * TW + 3, y + 36), cv2.FONT_HERSHEY_SIMPLEX, .45, (0, 255, 255), 1, cv2.LINE_AA)
        index.append({'page': page // ROWS_PER, 'id': item['id']})
    cv2.imwrite(str(out / f'{page // ROWS_PER:02d}.jpg'), canvas, [cv2.IMWRITE_JPEG_QUALITY, 82])
(out / 'index.json').write_text(json.dumps(index, indent=1), encoding='utf-8')
print(len(items), 'normal videos on', (len(items) + ROWS_PER - 1) // ROWS_PER, 'pages')
