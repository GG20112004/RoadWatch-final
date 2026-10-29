"""Stage 1 of the TAD accident set (Claude, 19 Oct 2026): review contact sheets.

One sheet per TAD video: up to 48 frames (8 x 6) at a fixed step of max(1 s, duration/48),
each stamped with its video time, so the reviewer can record the impact time, whether the
camera is a fixed surveillance view, and whether the "normal" videos really are normal.
  python work/tad_accident/make_sheets.py               all TAD videos  -> review/coarse/
  python work/tad_accident/make_sheets.py --zoom ID T   0.25 s frames over T-3..T+3 -> review/zoom/
Nothing is labelled here; verdicts go to work/tad_accident/review_verdicts.json by hand.
"""
import argparse
import json
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
WORK = ROOT / 'work/tad_accident'
COLS, ROWS, TW, TH = 8, 6, 240, 135


def grab(path, times):
    cap = cv2.VideoCapture(str(path))
    fps = cap.get(cv2.CAP_PROP_FPS)
    targets = [int(round(t * fps)) for t in times]
    out, index, wanted = {}, 0, set(targets)
    last = max(targets)
    while index <= last:
        ok, frame = cap.read()
        if not ok:
            break
        if index in wanted:
            out[index] = frame
        index += 1
    cap.release()
    return [(t, out.get(f)) for t, f in zip(times, targets)]


def sheet(frames, title, path, cols=COLS, rows=ROWS, tw=TW, th=TH):
    canvas = np.full((rows * th + 30, cols * tw, 3), 30, np.uint8)
    cv2.putText(canvas, title, (6, 21), cv2.FONT_HERSHEY_SIMPLEX, .6, (255, 255, 255), 1, cv2.LINE_AA)
    for k, (t, frame) in enumerate(frames[:cols * rows]):
        r, c = divmod(k, cols)
        y, x = 30 + r * th, c * tw
        if frame is not None:
            canvas[y:y + th, x:x + tw] = cv2.resize(frame, (tw, th), interpolation=cv2.INTER_AREA)
        cv2.rectangle(canvas, (x, y), (x + 62, y + 18), (0, 0, 0), -1)
        cv2.putText(canvas, f'{t:.2f}s', (x + 3, y + 14), cv2.FONT_HERSHEY_SIMPLEX, .45, (0, 255, 255), 1, cv2.LINE_AA)
    path.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(path), canvas, [cv2.IMWRITE_JPEG_QUALITY, 82])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--zoom', nargs=2, metavar=('ID', 'SECONDS'))
    args = parser.parse_args()
    items = {i['id']: i for i in json.loads((WORK / 'inventory.json').read_text(encoding='utf-8'))['items']
             if i['kind'] == 'tad' and not i.get('unreadable')}
    if args.zoom:
        item, centre = items[args.zoom[0]], float(args.zoom[1])
        end = item['frames'] / item['fps'] - 1 / item['fps']
        # 4 x 3 large tiles, 0.5 s apart, centred on T
        times = [round(t, 2) for t in np.arange(max(0, centre - 3), min(end, centre + 2.5) + 1e-6, .5)][:12]
        sheet(grab(ROOT / item['path'], times), f"{item['id']} zoom {centre:.2f}s",
              WORK / f"review/zoom/{item['id']}_{centre:.2f}.jpg", cols=4, rows=3, tw=480, th=270)
        return
    signatures = {}
    for n, item in enumerate(sorted(items.values(), key=lambda i: i['id']), 1):
        end = item['frames'] / item['fps'] - 1 / item['fps']
        step = max(1.0, end / (COLS * ROWS - 1))
        times = [round(t, 2) for t in np.arange(0, end + 1e-6, step)][:COLS * ROWS]
        frames = grab(ROOT / item['path'], times)
        # 64x36 grey median of the sheet frames: same-camera signature for scene grouping
        small = [cv2.resize(cv2.cvtColor(f, cv2.COLOR_BGR2GRAY), (64, 36), interpolation=cv2.INTER_AREA)
                 for _, f in frames if f is not None]
        signatures[item['id']] = np.median(np.stack(small), axis=0).round(1).flatten().tolist()
        sheet(frames,
              f"{item['id']}  folder={item['folder_label']}  {item['duration']:.1f}s  {item['width']}x{item['height']}  step {step:.2f}s  group {item['group']}",
              WORK / f"review/coarse/{item['id']}.jpg")
        if n % 50 == 0:
            print(f'{n}/{len(items)} sheets', flush=True)
    (WORK / 'scene_signatures.json').write_text(json.dumps(signatures), encoding='utf-8')


if __name__ == '__main__':
    main()
