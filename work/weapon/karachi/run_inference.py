"""Actual inference of the EXPERIMENTAL possible-weapon detector on the Karachi street CCTV candidate (Claude, 23 Oct 2026).
Unchanged: current weights (hash-checked against report.json), validation-chosen confidence 0.30, imgsz 640, and the
dashboard's confirmation rule (a candidate when two consecutive samples contain a box). Samples every 3rd frame
(10 per second at 30 fps), as work/weapon/check_videos.py did. No training, tuning or threshold change.
Writes inference.json (every sample with its boxes) and hits-sheet.jpg (frames with boxes, drawn) in this folder.
Usage: python work/weapon/karachi/run_inference.py"""
import json
from pathlib import Path

import cv2
import numpy as np

from edge.weapon_detector import PossibleWeaponDetector
from shared.incidents import sha256_file

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SOURCE = ROOT / 'work/demo_rules/clip_refresh/weapon_candidates/karachi_street_cctv.webm'
SHA = '3021be5d2d496827aedf641edf13d4be214d6d7d60ae8b99c946329bba25af9b'


def main():
    if sha256_file(SOURCE) != SHA:
        raise SystemExit('Source differs from its download receipt.')
    detector = PossibleWeaponDetector()
    assert abs(detector.threshold - 0.30) < 1e-9, detector.threshold
    cap = cv2.VideoCapture(str(SOURCE)); fps = cap.get(cv2.CAP_PROP_FPS); step = max(1, round(fps / 10))
    samples, hit_frames, index = [], {}, 0
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        if index % step == 0:
            t = round(index / fps, 3)
            score, boxes = detector.update(frame, t)
            samples.append({'seconds': t, 'score': round(score, 4), 'boxes': [{**b, 'box': [round(v, 4) for v in b['box']]} for b in boxes]})
            if boxes:
                hit_frames[t] = frame
        index += 1
    cap.release()
    result = {'source': SOURCE.relative_to(ROOT).as_posix(), 'source_sha256': SHA, 'model': detector.version,
              'threshold': detector.threshold, 'sample_rate_per_second': round(fps / step, 2), 'decoded_frames': index,
              'samples': samples, 'samples_with_box': sum(bool(s['boxes']) for s in samples),
              'candidates': detector.candidates, 'peak_score': detector.peak,
              'rule': 'candidate = boxes in 2 consecutive samples (one per episode); boxes only, never an alarm'}
    (HERE / 'inference.json').write_text(json.dumps(result, indent=1), encoding='utf-8')
    tiles = []
    for t, frame in list(hit_frames.items())[:24]:
        img = frame.copy(); h, w = img.shape[:2]
        for b in next(s for s in samples if s['seconds'] == t)['boxes']:
            x1, y1, x2, y2 = [round(v * s) for v, s in zip(b['box'], (w, h, w, h))]
            cv2.rectangle(img, (x1, y1), (x2, y2), (0, 0, 255), 3)
            cv2.putText(img, f"possible weapon {b['score']:.2f}", (x1, max(20, y1 - 8)), cv2.FONT_HERSHEY_SIMPLEX, .8, (0, 0, 255), 2)
        img = cv2.resize(img, (640, 360)); cv2.rectangle(img, (0, 0), (90, 24), (0, 0, 0), -1)
        cv2.putText(img, f'{t:.1f}s', (4, 18), cv2.FONT_HERSHEY_SIMPLEX, .65, (0, 255, 255), 2); tiles.append(img)
    if tiles:
        while len(tiles) % 3:
            tiles.append(np.zeros_like(tiles[0]))
        cv2.imwrite(str(HERE / 'hits-sheet.jpg'), np.vstack([np.hstack(tiles[i:i + 3]) for i in range(0, len(tiles), 3)]))
    print(json.dumps({k: result[k] for k in ('samples_with_box', 'candidates', 'peak_score', 'decoded_frames', 'threshold')}))
    print('box times:', [s['seconds'] for s in samples if s['boxes']])


if __name__ == '__main__':
    main()
