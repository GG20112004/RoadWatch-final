"""Does a vehicle-overlap gate stop accident.pt firing on pedestrian groups without losing real
accidents? (Claude, 19 Oct 2026). Diagnostic only; no app code, model or threshold changes.

Rule, fixed before looking at any result here:
  an accident.pt box counts only if it overlaps (any intersection) a vehicle box from the existing
  yolov8n object model: bicycle / car / motorcycle / bus / truck at confidence >= 0.25.
Alarm rule unchanged: two consecutive 0.3 s samples with accident score >= 0.60.

Data:
  * TAD VALIDATION windows only (data/training/tad-accident-reviewed.json, split == 'val';
    247 visually reviewed 2 s clips). The frozen accident test is NOT read.
  * The 16 street-library development clips (original sources over their intervals).
Output: work/fall_false_alarm/vehicle_gate.json
"""
import json
from pathlib import Path

import cv2
from ultralytics import YOLO

from shared.street_video_library import street_videos, ROOT

VEHICLES = [1, 2, 3, 5, 7]
VEHICLE_CONF = .25
ALARM = .6
accident = YOLO(str(ROOT / 'artifacts/models/accident.pt'))
objects = YOLO(str(ROOT / 'artifacts/models/road_objects_yolov8n.pt'))


def overlaps(a, b):
    return min(a[2], b[2]) > max(a[0], b[0]) and min(a[3], b[3]) > max(a[1], b[1])


def scores(path, start=None, end=None):
    """Per-sample (raw, gated) accident scores at the road check's cadence."""
    cap = cv2.VideoCapture(str(path)); fps = cap.get(cv2.CAP_PROP_FPS)
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    first = round(start * fps) if start is not None else 0
    last = min(total, round(end * fps)) if end is not None else total
    step, out, index = max(1, round(fps / 3.2)), [], 0
    while index < last:
        ok, frame = cap.read()
        if not ok:
            break
        if index >= first and (index - first) % step == 0:
            a = accident.predict(frame, verbose=False, conf=.1)[0]
            v = objects.predict(frame, verbose=False, conf=VEHICLE_CONF, classes=VEHICLES)[0]
            vboxes = v.boxes.xyxy.cpu().tolist()
            raw = gated = 0.
            for box, c in zip(a.boxes.xyxy.cpu().tolist(), a.boxes.conf.cpu().tolist()):
                raw = max(raw, c)
                if any(overlaps(box, vb) for vb in vboxes):
                    gated = max(gated, c)
            out.append((raw, gated))
        index += 1
    cap.release()
    return out


def alarm(values):
    return any(a >= ALARM and b >= ALARM for a, b in zip(values, values[1:]))


def metrics(rows, key):
    tp = sum(r['truth'] and r[key] for r in rows); fp = sum(not r['truth'] and r[key] for r in rows)
    fn = sum(r['truth'] and not r[key] for r in rows); tn = len(rows) - tp - fp - fn
    return {'tp': tp, 'fp': fp, 'tn': tn, 'fn': fn,
            'precision': round(tp / (tp + fp), 3) if tp + fp else None,
            'recall': round(tp / (tp + fn), 3) if tp + fn else None,
            'f1': round(2 * tp / (2 * tp + fp + fn), 3) if 2 * tp + fp + fn else None}


def main():
    manifest = json.loads((ROOT / 'data/training/tad-accident-reviewed.json').read_text(encoding='utf-8'))
    val = []
    for w in manifest['windows']:
        if w['split'] != 'val':
            continue
        s = scores(ROOT / w['path'])
        val.append({'id': w['id'], 'truth': w['labels']['accident'],
                    'raw': alarm([r for r, _ in s]), 'gated': alarm([g for _, g in s])})
    library = []
    for cid, clip in street_videos().items():
        a, b = clip['source_interval_seconds']
        s = scores(ROOT / clip['source_path'], a, b)
        library.append({'clip': cid, 'reference_role': clip['role'],
                        'raw_alarm': alarm([r for r, _ in s]), 'gated_alarm': alarm([g for _, g in s]),
                        'raw_peak': round(max(r for r, _ in s), 3), 'gated_peak': round(max(g for _, g in s), 3)})
    result = {'rule': f'accident box must overlap a yolov8n vehicle (classes {VEHICLES}, conf >= {VEHICLE_CONF}); '
                      'alarm = two consecutive samples >= 0.60 (unchanged)',
              'tad_validation_windows': len(val),
              'tad_validation': {'accident.pt as deployed': metrics(val, 'raw'), 'with vehicle gate': metrics(val, 'gated')},
              'library_dev_clips': library,
              'note': 'Frozen accident test not used. accident.pt is the existing third-party model; '
                      'its training data and TAD overlap are unknown, so TAD numbers are indicative only.'}
    out = ROOT / 'work/fall_false_alarm/vehicle_gate.json'
    out.write_text(json.dumps(result, indent=2), encoding='utf-8')
    print(json.dumps({k: result[k] for k in ('tad_validation_windows', 'tad_validation')}, indent=2))
    for r in library:
        print(r)


if __name__ == '__main__':
    main()
