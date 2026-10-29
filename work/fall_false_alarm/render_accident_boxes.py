"""Diagnostic only (Claude, 19 Oct 2026): why does accident.pt alarm on the RSU fall pair?
Decodes each library clip's original source over its interval at the road check's 0.3 s cadence,
runs the unchanged accident.pt (conf 0.1, as LiveModels), records the per-sample score, and draws
every box >=0.3 (score in label) on 12 frames around the highest-scoring samples. No model,
threshold or app code is touched. Output: work/fall_false_alarm/<clip>.jpg and scores.json."""
import json, sys
from pathlib import Path
import cv2, numpy as np
from ultralytics import YOLO
from shared.street_video_library import street_videos, ROOT

OUT = ROOT / 'work/fall_false_alarm'
model = YOLO(str(ROOT / 'artifacts/models/accident.pt'))
clips = street_videos()
summary = {}
for cid in sys.argv[1:]:
    clip = clips[cid]; start, end = clip['source_interval_seconds']
    cap = cv2.VideoCapture(str(ROOT / clip['source_path'])); fps = cap.get(cv2.CAP_PROP_FPS)
    first, last, step = round(start * fps), round(end * fps), max(1, round(fps / 3.2))
    samples, index = [], 0
    while index < last:
        ok, frame = cap.read()
        if not ok: break
        if index >= first and (index - first) % step == 0:
            r = model.predict(frame, verbose=False, conf=0.1)[0]
            boxes = [(b, c) for b, c in zip(r.boxes.xyxy.cpu().tolist(), r.boxes.conf.cpu().tolist())]
            samples.append(((index - first) / fps, max([c for _, c in boxes], default=0.), boxes, frame))
        index += 1
    cap.release()
    summary[cid] = [(round(t, 2), round(s, 3)) for t, s, _, _ in samples]
    top = sorted(range(len(samples)), key=lambda i: -samples[i][1])[:12]
    tiles = []
    for i in sorted(top):
        t, s, boxes, frame = samples[i]
        img = frame.copy()
        for (x1, y1, x2, y2), c in boxes:
            if c >= .3:
                colour = (0, 0, 255) if c >= .6 else (0, 200, 255)
                cv2.rectangle(img, (int(x1), int(y1)), (int(x2), int(y2)), colour, max(2, img.shape[1] // 300))
                cv2.putText(img, f'{c:.2f}', (int(x1), max(20, int(y1) - 8)), cv2.FONT_HERSHEY_SIMPLEX, img.shape[1] / 900, colour, 2)
        img = cv2.resize(img, (480, int(480 * img.shape[0] / img.shape[1])))
        cv2.rectangle(img, (0, 0), (150, 24), (0, 0, 0), -1)
        cv2.putText(img, f'{t:.1f}s max {s:.2f}', (4, 17), cv2.FONT_HERSHEY_SIMPLEX, .5, (0, 255, 255), 1)
        tiles.append(img)
    while len(tiles) % 4: tiles.append(np.zeros_like(tiles[0]))
    rows = [np.hstack(tiles[k:k + 4]) for k in range(0, len(tiles), 4)]
    cv2.imwrite(str(OUT / f'{cid}.jpg'), np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 85])
    print(cid, 'samples', len(samples), 'frames >=0.6:', sum(s >= .6 for _, s, _, _ in samples), 'size', samples[0][3].shape)
(OUT / 'scores.json').write_text(json.dumps(summary, indent=1), encoding='utf-8')
