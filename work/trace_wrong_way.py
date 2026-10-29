"""Local numeric diagnostic; never saves input pixels or production incidents."""
import json
import math
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import cv2
from ultralytics import YOLO
from edge.scene_tracker import SceneTracker, CLASSES
from shared.traffic_rules import TrafficRules, foot, in_area, DIRECTIONS
from shared.traffic_evaluation import source_timestamps
from shared.incidents import sha256_file

manifest = json.loads((ROOT/'data/evaluation/traffic_rules_manifest.json').read_text())
clip = next(row for row in manifest['clips'] if row['id'] == 'ota-wrong-way-01')
print('Clip keys:', list(clip))
path = ROOT/clip['path']
assert sha256_file(path) == clip['source_sha256']
capture = cv2.VideoCapture(str(path))
fps = capture.get(cv2.CAP_PROP_FPS)
clock = source_timestamps(clip, ROOT, int(capture.get(cv2.CAP_PROP_FRAME_COUNT)))
model = YOLO(str(ROOT/'artifacts/models/road_objects_yolov8n.pt'))
tracker, rules = SceneTracker(), TrafficRules(clip['config'])
rows, events = [], []
frame_number = 0
try:
    while True:
        ok, frame = capture.read()
        if not ok:
            break
        if frame_number % round(fps*.3) == 0:
            t = clock[frame_number]
            h, w = frame.shape[:2]
            result = model.predict(frame, conf=.1, iou=.7, imgsz=640, max_det=100,
                classes=list(CLASSES), device=0, verbose=False, save=False, show=False)[0]
            objects = tracker.update(result.boxes, t, (w,h))
            found, report = rules.update(t, objects, (w,h))
            events.extend(found)
            diagnostic = []
            for obj in objects:
                state = rules.tracks[obj['track_id']]
                entry = {**obj, 'inside_lane':in_area(foot(obj), rules.config['lane'])}
                if state['path']:
                    first, anchor = state['path'][0]
                    last, p = state['path'][-1]
                    expected = DIRECTIONS[rules.config['direction']]
                    entry.update(span=t-first, observations=len(state['path']),
                        reverse_distance=max(0., -sum((p[i]-anchor[i])*expected[i] for i in (0,1))))
                diagnostic.append(entry)
            rows.append({'time':t, 'source_size':[w,h], 'detections':result.boxes.data.cpu().tolist(),
                'objects':diagnostic, 'report':report})
            if t >= 10:
                print(round(t,3), [(o['track_id'],o['class_name'],[round(v,3) for v in foot(o)],
                    round(o.get('span',0),2),round(o.get('reverse_distance',0),3), o['inside_lane']) for o in diagnostic])
            model.predictor.results = model.predictor.batch = model.predictor.dataset = None
        frame_number += 1
finally:
    capture.release()
output = ROOT/'work/wrong-way-baseline-trace.json'
output.write_text(json.dumps({'clip_id':clip['id'], 'config':clip['config'],
    'source_sha256':clip['source_sha256'], 'rows':rows, 'events':events}, indent=2))
print('Events:', len(events), 'Trace:', output)
