"""Upload a video file and run it as a live camera source (Claude, 22 Oct 2026).

The file goes through the real live path: CameraWorker + LiveModels (accident, fight, object/pose tracking, scene and
traffic rules, alert gate, incident recorder), released at real-time pace like a camera. Optional extras from Codex's
handover (work/demo_rules/HANDOVER.md): DemoRules (restricted zone, fall, crowd surge) and Gowri's own fight model
(FightDemoScorer). Their alarms drive the same siren, banner and chart but are not written to the incident queue.
The separately enabled experimental possible-weapon option can escalate to a siren only when the configured crowd
index stays high for five seconds. This does not verify that an object is a real weapon or that it caused the crowd
response."""
import hashlib
import math
import threading
import time
from collections import deque
from pathlib import Path

import cv2
import numpy as np

from edge.live_monitor import CameraWorker, LiveModels, ROOT
from shared.camera_locations import get_camera_location
from shared.live_incidents import LiveIncidentRecorder
from shared.scene_config import get_scene_config
from shared.scene_events import SceneEventRecorder

RULE_LABEL = 'rule-based, demo-tuned, not measured'
FIGHT_LABEL = 'trained video model, demo replay; not remeasured'
EXTRAS = {'restricted_zone': ('Restricted zone (virtual demo polygon)', RULE_LABEL),
          'fall': ('Fall', RULE_LABEL),
          'crowd_risk': ('Crowd surge (not stampede)', RULE_LABEL),
          'fight': ('Fight, own trained model', FIGHT_LABEL)}
VIDEO_TYPES = ['mp4', 'avi', 'mov', 'mkv', 'm4v']
UPLOAD_DIR = 'storage/uploaded_videos'


def extra_label(kind):
    name, label = EXTRAS[kind]
    return f'{name} — {label}'


def save_upload(filename, data, root=ROOT):
    """Keep the user's file locally under its fingerprint; refuse anything OpenCV cannot decode."""
    suffix = Path(filename).suffix.lower()
    if suffix.lstrip('.') not in VIDEO_TYPES:
        raise ValueError('Choose an MP4, AVI, MOV, MKV or M4V video.')
    if not data:
        raise ValueError('The uploaded file is empty.')
    directory = Path(root) / UPLOAD_DIR
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / (hashlib.sha256(data).hexdigest() + suffix)
    if not path.is_file():
        path.write_bytes(data)
    capture = cv2.VideoCapture(str(path))
    fps, frames = capture.get(cv2.CAP_PROP_FPS), capture.get(cv2.CAP_PROP_FRAME_COUNT)
    ok = capture.isOpened() and capture.read()[0]
    capture.release()
    if not ok or not math.isfinite(fps) or fps <= 0:
        path.unlink(missing_ok=True)
        raise ValueError('This video cannot be decoded. Try an H.264 MP4.')
    return path, frames / fps if frames > 0 else None


class UploadedSource:
    """Neither a webcam index nor a stream URL, so it is never shown as one and never collides with a camera."""
    def __init__(self, path, filename, extras=()):
        self.path, self.filename, self.extras = Path(path), filename, tuple(extras)

    def __repr__(self):
        return 'uploaded video'


class PacedVideoCapture:
    """A local file released at real-time pace, like a camera. When inference is slower than real time, the frames in
    between are still decoded (the own fight model needs every frame) but only the newest is returned."""
    def __init__(self, path, detectors, clock=time.monotonic, sleep=time.sleep):
        self.capture = cv2.VideoCapture(str(path))
        self.fps = self.capture.get(cv2.CAP_PROP_FPS)
        self.detectors, self.clock, self.sleep = detectors, clock, sleep
        self.index, self.start = 0, None

    def isOpened(self):
        return self.capture.isOpened() and math.isfinite(self.fps) and self.fps > 0

    def read(self):
        if self.start is None:
            self.start = self.clock()
        due = (self.clock() - self.start) * self.fps
        if self.index > due:
            self.sleep(min((self.index - due) / self.fps, 1.))
        while True:
            ok, frame = self.capture.read()
            if not ok:
                self.detectors.finished = True
                return False, None
            seconds = self.index / self.fps
            self.index += 1
            self.detectors.feed_frame(frame, seconds)
            if self.index >= (self.clock() - self.start) * self.fps:
                self.detectors.position = seconds
                return True, frame

    def release(self):
        self.capture.release()


class UploadedDetectors:
    """Codex's opt-in demo detectors for one playback session (new engine per start, per the handover)."""
    def __init__(self, enabled=()):
        rules = [k for k in enabled if k in ('restricted_zone', 'fall', 'crowd_risk')]
        self.enabled = tuple(enabled)
        self.rules = self.fight = None
        self.versions = {}
        if rules:
            from edge.rules_demo import DemoRules
            self.rules = DemoRules(rules)
            self.versions['demo_rules'] = RULE_LABEL
        if 'fight' in enabled:
            from edge.rules_fight import FightDemoScorer
            self.fight = FightDemoScorer()
            self.versions['own_fight'] = self.fight.version
        self.lock = threading.Lock()
        self.history = deque(maxlen=240)
        self.pending, self.worker = [], None
        self.finished, self.position, self.sequence = False, 0., 0
        self.last_gray = self.last_time = None

    def feed_frame(self, frame, seconds):
        if self.fight is not None:
            row = self.fight.update(frame, seconds)
            if row:
                self.pending.append(row)

    def camera_motion(self, frame, seconds):
        # Same global-motion measure as the demo extractor: median Farneback flow, image widths per second.
        gray = cv2.resize(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY), (160, 90))
        motion = 0.
        if self.last_gray is not None and seconds > self.last_time:
            flow = cv2.calcOpticalFlowFarneback(self.last_gray, gray, None, .5, 2, 11, 2, 5, 1.1, 0)
            motion = float(np.median(np.linalg.norm(flow, axis=2))) / 160 / (seconds - self.last_time)
        self.last_gray, self.last_time = gray, seconds
        return motion

    def after_infer(self, frame, boxes, timestamp):
        seconds, rows = self.position, self.pending
        self.pending = []
        if self.rules is not None:
            objects = [item for item in boxes if item.get('track_id')]
            motion = self.camera_motion(frame, seconds)
            if self.rules.last_time is None or seconds > self.rules.last_time:
                rows += self.rules.update(seconds, objects, (frame.shape[1], frame.shape[0]), motion)
        sample = {'clock': timestamp, 'video_seconds': seconds}
        for row in rows:
            key = 'own_fight_score' if row['kind'] == 'fight' else row['kind'] + '_rule_index'
            sample[key] = row.get('score') if row['kind'] == 'fight' else row.get('index')
            if row['alarm']:
                self.alarm(row['kind'], timestamp, row.get('seconds', seconds))
        with self.lock:
            self.history.append(sample)

    def alarm(self, kind, timestamp, seconds):
        # The recorded alarm flag (not index == 100) is the event. Feeds the worker's alert list -> siren, banner, chart.
        if self.worker is None:
            return
        gate = self.worker.alert_gate
        self.sequence += 1
        name, label = EXTRAS[kind]
        gate.alerts.append({'id': f'{gate.session}:demo:{self.sequence}', 'camera': self.worker.name,
                            'category': f'{name.split(" (")[0]} ({label})', 'clock': timestamp, 'video_seconds': seconds})

    def snapshot_rows(self):
        with self.lock:
            return list(self.history)


class UploadedModels:
    """The shared LiveModels, followed by the optional demo detectors on the same frame and tracked objects."""
    def __init__(self, base, detectors):
        self.base, self.detectors = base, detectors
        self.versions = {**base.versions, **detectors.versions}

    def infer(self, frame, window, timestamp):
        score, fight, boxes = self.base.infer(frame, window, timestamp)
        self.detectors.after_infer(frame, boxes, timestamp)
        return score, fight, boxes


class UploadedVideoWorker(CameraWorker):
    def __init__(self, name, upload, models, show_camera=True, detectors=None, **kwargs):
        super().__init__(name, 0, models, show_camera, **kwargs)  # 0 only satisfies the camera check; replaced below
        self.source = self.upload = upload
        self.detectors = detectors or UploadedDetectors()
        self.capture_factory = lambda source: PacedVideoCapture(source.path, self.detectors)
        if 'fall' in upload.extras:
            self.window.fall_enabled = True  # pose keypoints for the fall rule; the existing fall rule stays as configured

    def snapshot(self):
        snapshot = super().snapshot()
        extra = {row['clock']: row for row in self.detectors.snapshot_rows()}
        snapshot['history'] = [{**row, **extra.get(row['clock'], {})} for row in snapshot['history']]
        snapshot['video_seconds'] = self.detectors.position
        snapshot['video_finished'] = self.detectors.finished
        if self.detectors.finished and snapshot['status'].startswith('Camera disconnected'):
            snapshot['status'] = 'Video finished'  # end of file, not a camera fault
        return snapshot


def add_uploaded(hub, name, path, filename, extras=(), show_camera=True):
    name = name.strip()
    if not name or len(name) > 40:
        raise ValueError('Enter a camera name of 1 to 40 characters.')
    if name in hub.workers:
        raise ValueError('This camera name already exists. Remove it or use another name.')
    if len(hub.workers) >= 4:
        raise ValueError('This prototype supports at most four configured cameras.')
    if set(extras) - set(EXTRAS):
        raise ValueError('Unknown demo detector.')
    hub.workers[name] = UploadedVideoWorker(name, UploadedSource(path, filename, extras), None, show_camera,
                                            location=get_camera_location(hub.database, name),
                                            scene_config=get_scene_config(hub.database, name))


def start_uploaded(hub, name, weapon_crowd_enabled=False):
    """Like CameraHub.start, for a file source; each start is a new playback session from the beginning."""
    old = hub.workers[name]
    if old.thread.is_alive():
        return
    if weapon_crowd_enabled and not old.traffic_rules.config['crowd_enabled']:
        raise ValueError('Enable crowd monitoring and confirm a fixed camera in the highway/crowd settings first.')
    models = hub.prepare_models(weapon_crowd_enabled)
    if old.scene_config.get('teammate_enabled', False):
        models.prepare_teammate()
    detectors = UploadedDetectors(old.upload.extras)
    recorder = LiveIncidentRecorder(ROOT, hub.database, old.name, models.versions, location=old.location)
    scene_recorder = SceneEventRecorder(ROOT, hub.database, old.name, models.versions, old.location, old.scene_config)
    worker = UploadedVideoWorker(old.name, old.upload, UploadedModels(models, detectors), old.show_camera, detectors,
                                 recorder=recorder, location=old.location, scene_config=old.scene_config,
                                 scene_recorder=scene_recorder, weapon_crowd_enabled=weapon_crowd_enabled)
    detectors.worker = worker
    hub.workers[name] = worker
    worker.start()
