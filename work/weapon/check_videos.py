"""Run the experimental possible-weapon detector on Codex's three SCVD 'Weaponized' replay videos (Claude, 21 Oct 2026).
Qualitative check only: these videos have no boxes, so no accuracy is computed. Uses the run's validation-chosen
threshold and the same rule the dashboard uses (a 'possible weapon' candidate needs boxes in 2 consecutive samples).
Samples every frame at ~10 per second. Writes <run>/video-check.json and a sheet per video with boxes drawn
(only frames with a box, plus the frames before/after), so the result can be reviewed by eye.
Usage: python work/weapon/check_videos.py <run dir>"""
import json
import sys
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
VIDEOS = sorted((ROOT / 'data/external/weapon_scvd_replay/originals').glob('*.avi'))
NAMES = ['handgun', 'knife']


def main(run):
    run = ROOT / run
    from ultralytics import YOLO
    model = YOLO(str(run / 'weights/best.pt'))
    threshold = json.loads((run / 'threshold-selection.json').read_text())['selected_threshold']
    summary = []
    for video in VIDEOS:
        cap = cv2.VideoCapture(str(video)); fps = cap.get(cv2.CAP_PROP_FPS) or 30.
        step, index, samples, frames = max(1, round(fps / 10)), 0, [], []
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            if index % step == 0:
                r = model.predict(frame, conf=threshold, verbose=False, imgsz=640)[0]
                boxes = [{'class': NAMES[int(c)], 'conf': round(float(s), 3), 'box': [round(v) for v in b]}
                         for b, c, s in zip(r.boxes.xyxy.cpu().tolist(), r.boxes.cls.cpu().tolist(), r.boxes.conf.cpu().tolist())]
                samples.append({'time': round(index / fps, 2), 'boxes': boxes}); frames.append(frame)
            index += 1
        cap.release()
        hits = [i for i, s in enumerate(samples) if s['boxes']]
        candidates = [samples[i]['time'] for i in range(1, len(samples))
                      if samples[i]['boxes'] and samples[i - 1]['boxes'] and not (i >= 2 and samples[i - 2]['boxes'])]
        show = sorted({j for i in hits for j in (i - 1, i, i + 1) if 0 <= j < len(samples)})[:24] or list(range(0, len(samples), max(1, len(samples) // 12)))[:12]
        tiles = []
        for i in show:
            img = frames[i].copy()
            for b in samples[i]['boxes']:
                x1, y1, x2, y2 = b['box']
                cv2.rectangle(img, (x1, y1), (x2, y2), (0, 0, 255), 3)
                cv2.putText(img, f"possible weapon ({b['class']} {b['conf']:.2f})", (x1, max(18, y1 - 6)), cv2.FONT_HERSHEY_SIMPLEX, .6, (0, 0, 255), 2)
            img = cv2.resize(img, (480, int(480 * img.shape[0] / img.shape[1])))
            cv2.rectangle(img, (0, 0), (90, 22), (0, 0, 0), -1)
            cv2.putText(img, f"{samples[i]['time']:.2f}s", (4, 16), cv2.FONT_HERSHEY_SIMPLEX, .5, (0, 255, 255), 1)
            tiles.append(img)
        while len(tiles) % 4:
            tiles.append(np.zeros_like(tiles[0]))
        sheet = np.vstack([np.hstack(tiles[k:k + 4]) for k in range(0, len(tiles), 4)])
        cv2.imwrite(str(run / f'video-check-{video.stem}.jpg'), sheet, [cv2.IMWRITE_JPEG_QUALITY, 85])
        summary.append({'video': video.relative_to(ROOT).as_posix(), 'samples': len(samples), 'samples_with_box': len(hits),
                        'first_box_time': samples[hits[0]]['time'] if hits else None, 'candidates_at': candidates,
                        'max_conf': max((b['conf'] for s in samples for b in s['boxes']), default=None),
                        'classes': sorted({b['class'] for s in samples for b in s['boxes']}),
                        'sheet': f'video-check-{video.stem}.jpg', 'per_sample': samples})
        print(video.stem, 'samples', len(samples), 'with box', len(hits), 'candidates at', candidates,
              'max conf', summary[-1]['max_conf'], summary[-1]['classes'])
    (run / 'video-check.json').write_text(json.dumps({'threshold': threshold, 'videos': summary,
        'note': 'Qualitative check on unlabelled publisher videos; not an accuracy measurement.'}, indent=1), encoding='utf-8')


if __name__ == '__main__':
    main(sys.argv[1])
