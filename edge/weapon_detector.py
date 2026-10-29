"""EXPERIMENTAL 'possible weapon' detector for the road-video check (Claude, 21 Oct 2026).

A YOLOv8n fine-tuned on staged university CCTV (handgun / knife boxes; work/weapon/). Its boxes are shown and recorded
as "possible weapon" only: offline video replay never routes it to the alarm gate; live monitoring can use a separate
opt-in sustained-crowd rule, but it does not say who holds the object or why, and its
confidence is not a probability of danger. Validation is one held-out camera (no frozen test). Off by default.
Loads only a run whose weights match report.json and uses the threshold chosen on validation (threshold-selection.json).
A candidate is recorded when two consecutive samples contain a box (one per episode), like the other offline options.
"""
import json
from pathlib import Path

from shared.incidents import sha256_file
from shared.training_data import ROOT

RUNS = ROOT / 'artifacts/models/weapon'
LABEL = 'possible weapon'


def latest_run(runs=RUNS):
    done = sorted(p.parent for p in Path(runs).glob('*/report.json'))
    return done[-1] if done else None


class PossibleWeaponDetector:
    def __init__(self, run=None, model=None, device=None):
        run = Path(run) if run else latest_run()
        if run is None:
            raise ValueError('No trained possible-weapon run found.')
        report = json.loads((run / 'report.json').read_text(encoding='utf-8'))
        weights = run / 'weights/best.pt'
        if sha256_file(weights) != report['checkpoint_sha256']:
            raise ValueError('Possible-weapon weights differ from their training report.')
        selection = json.loads((run / 'threshold-selection.json').read_text(encoding='utf-8'))
        if selection['checkpoint_sha256'] != report['checkpoint_sha256']:
            raise ValueError('Threshold selection belongs to another checkpoint.')
        self.threshold = float(selection['selected_threshold'])
        if model is None:
            from ultralytics import YOLO
            model = YOLO(str(weights))
        self.model, self.device = model, device
        self.version = f"possible-weapon-yolov8n:{report['checkpoint_sha256']}"
        self.run = run
        self.reset()

    def reset(self):
        self.run_length, self.candidates, self.peak = 0, [], None

    def update(self, frame, timestamp):
        """Return (max confidence or 0.0, boxes) for one BGR frame; boxes carry normalized xyxy and the label."""
        kwargs = {'conf': self.threshold, 'verbose': False, 'imgsz': 640}
        if self.device is not None:
            kwargs['device'] = self.device
        r = self.model.predict(frame, **kwargs)[0]
        h, w = frame.shape[:2]
        boxes = [{'kind': LABEL, 'box': [b[0] / w, b[1] / h, b[2] / w, b[3] / h], 'score': float(s)}
                 for b, s in zip(r.boxes.xyxy.cpu().tolist(), r.boxes.conf.cpu().tolist())]
        score = max((b['score'] for b in boxes), default=0.)
        self.peak = score if self.peak is None else max(self.peak, score)
        self.run_length = self.run_length + 1 if boxes else 0
        if self.run_length == 2:
            self.candidates.append({'clock': round(timestamp, 3), 'score': round(score, 4)})
        return score, boxes
