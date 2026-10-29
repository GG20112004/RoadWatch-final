"""Bounded in-memory camera monitoring; raw video is never written to disk."""
from collections import deque
from datetime import datetime, timezone
import os
from pathlib import Path
import threading
import time
from urllib.parse import urlsplit

import cv2
import numpy as np

from shared.incidents import sha256_file
from shared.live_incidents import LiveIncidentRecorder
from shared.camera_locations import get_camera_location, save_camera_location
from shared.scene_config import get_scene_config, save_scene_config
from shared.scene_rules import SceneRules, scene_context, box_iou
from shared.scene_events import SceneEventRecorder
from shared.traffic_rules import TrafficRules, DIRECTIONS
from shared.alert_policy import LiveAlertGate
from shared.weapon_crowd_escalation import WeaponCrowdEscalation
from edge.scene_tracker import SceneTracker, CLASSES

ROOT = Path(__file__).resolve().parents[1]


class TemporalWindow:
    def __init__(self, size=8, max_gap=0.7):
        self.samples = deque(maxlen=size)
        self.last_time = None
        self.max_gap = max_gap
        self.object_tracker = SceneTracker()
        self.fall_enabled = False
        self.teammate_enabled = False
        self.human_window = None
        self.human_report = None
        self.human_candidates = []
        self.human_failed = False
        self.session_started = 0

    def append(self, timestamp, feature):
        if self.last_time is not None and (timestamp <= self.last_time or timestamp-self.last_time > self.max_gap):
            self.samples.clear()
        self.last_time = timestamp
        self.samples.append(feature)
        return np.asarray(self.samples, dtype=np.float32)[None] if len(self.samples) == self.samples.maxlen else None


def sample_summary(history, now, seconds=60):
    recent = [sample for sample in history if now-sample['clock'] <= seconds]
    valid = [row for row in recent if row['accident_score'] is not None and row['fight_score'] is not None]
    flagged = sum(row['accident_score'] >= 0.6 or row['fight_score'] > 0.8 for row in valid)
    return {'valid_samples': len(valid), 'flagged_samples': flagged,
            'flagged_share': flagged/len(valid) if valid else None,
            'insufficient_samples': len(recent)-len(valid)}


def validate_source(source):
    if isinstance(source, int) and 0 <= source <= 10:
        return
    if isinstance(source, str) and urlsplit(source).scheme.lower() in ('rtsp', 'http', 'https') and urlsplit(source).hostname:
        return
    raise ValueError('Choose a webcam index or an RTSP/HTTP camera URL.')


class LiveModels:
    """Serialize shared inference; feature histories belong to each camera worker."""
    def __init__(self, enable_objects=True):
        config_dir = ROOT / '.ultralytics'
        config_dir.mkdir(parents=True, exist_ok=True)
        os.environ['YOLO_CONFIG_DIR'] = str(config_dir)
        os.environ['YOLO_AUTOINSTALL'] = 'false'
        import onnxruntime as ort
        import torch
        from ultralytics import YOLO
        from edge.demo_fight import fight_score, letterbox_image
        self.fight_score = fight_score
        self.letterbox = letterbox_image
        self.lock = threading.Lock()
        self.device = 0 if torch.cuda.is_available() else 'cpu'
        self.accident = YOLO(str(ROOT / 'artifacts/models/accident.pt'))
        self.objects = YOLO(str(ROOT/'artifacts/models/road_objects_yolov8n.pt')) if enable_objects else None
        if self.objects is not None and any(self.objects.names.get(label) != name for label,name in CLASSES.items()):
            raise RuntimeError('Unexpected road-object model classes.')
        self.pose = None
        self.teammate = None
        self.weapon = None
        if set(self.accident.names.values()) != {'Accident'}:
            raise RuntimeError('Unexpected accident model classes')
        options = ort.SessionOptions()
        options.intra_op_num_threads = 2
        self.detector = ort.InferenceSession(str(ROOT/'artifacts/models/fight/violence_yolo.onnx'), sess_options=options, providers=['CPUExecutionProvider'])
        self.classifier = ort.InferenceSession(str(ROOT/'artifacts/models/fight/temporal_classifier.onnx'), sess_options=options, providers=['CPUExecutionProvider'])
        self.height, self.width = self.detector.get_inputs()[0].shape[-2:]
        self.versions = {
            'accident': 'accident.pt:' + sha256_file(ROOT/'artifacts/models/accident.pt'),
            'fight': 'detector:' + sha256_file(ROOT/'artifacts/models/fight/violence_yolo.onnx')
                     + ';classifier:' + sha256_file(ROOT/'artifacts/models/fight/temporal_classifier.onnx')}

        if self.objects is not None:
            self.versions['objects'] = 'yolov8n:' + sha256_file(ROOT/'artifacts/models/road_objects_yolov8n.pt')
            self.versions['pose'] = 'yolov8n-pose:' + sha256_file(ROOT/'artifacts/models/road_pose_yolov8n.pt')

    def enable_weapon(self):
        """Load the experimental weapon model only when a camera explicitly opts in."""
        with self.lock:
            if self.weapon is None:
                from edge.weapon_detector import PossibleWeaponDetector
                self.weapon = PossibleWeaponDetector(device=self.device)
                self.versions['possible_weapon'] = self.weapon.version
        return self.weapon

    def prepare_teammate(self):
        if self.teammate is None:
            from edge.teammate_human_monitor import TeammateHumanEngine
            self.teammate = TeammateHumanEngine()
            self.versions['teammate'] = self.teammate.version

    def infer(self, frame, window, timestamp):
        with self.lock:
            window.human_candidates = []
            window.human_report = None
            result = self.accident.predict(frame, device=self.device, verbose=False, conf=0.1,
                                           save=False, show=False, save_txt=False, save_crop=False)[0]
            boxes = []
            score = 0.0
            for xy, confidence in zip(result.boxes.xyxyn.cpu().tolist(), result.boxes.conf.cpu().tolist()):
                score = max(score, confidence)
                if confidence >= 0.6:
                    boxes.append({'box': xy, 'kind': 'Accident region', 'score': confidence})
            del result
            # Avoid leaving caller frames in the shared predictor after this call.
            self.accident.predictor.results = None
            self.accident.predictor.batch = None
            self.accident.predictor.dataset = None
            image, scale, px, py = self.letterbox(frame, (self.width, self.height))
            tensor = np.ascontiguousarray(image.transpose(2, 0, 1)[None], dtype=np.float32)/255.0
            outputs = self.detector.run(None, {self.detector.get_inputs()[0].name: tensor})
            features = outputs[-1][0].copy()
            sequence = window.append(timestamp, features)
            fight = None
            if sequence is not None:
                logits = self.classifier.run(None, {self.classifier.get_inputs()[0].name: sequence})[0]
                fight = self.fight_score(logits)
            height, width = frame.shape[:2]
            for detection in outputs[0][0]:
                x1, y1, x2, y2, confidence, *_ = detection
                if confidence >= 0.25:
                    coordinates = [(x1-px)/scale/width, (y1-py)/scale/height,
                                   (x2-px)/scale/width, (y2-py)/scale/height]
                    boxes.append({'box': np.clip(coordinates, 0, 1).tolist(), 'kind': 'Fight-model region', 'score': float(confidence)})
            if self.objects is not None:
                detected = self.objects.predict(frame, device=self.device, classes=list(CLASSES), conf=.1,max_det=100,
                    verbose=False, save=False, show=False, save_txt=False, save_crop=False)[0]
                objects = window.object_tracker.update(detected.boxes, timestamp, (width, height))
                self.objects.predictor.results = None
                self.objects.predictor.batch = None
                self.objects.predictor.dataset = None
                del detected
                if window.fall_enabled:
                    if self.pose is None:
                        from ultralytics import YOLO
                        self.pose = YOLO(str(ROOT/'artifacts/models/road_pose_yolov8n.pt'))
                    poses = self.pose.predict(frame, device=self.device, verbose=False, conf=.25,
                        save=False, show=False, save_txt=False, save_crop=False)[0]
                    available = set(range(len(poses.boxes)))
                    if poses.keypoints is not None:
                        pose_boxes = poses.boxes.xyxyn.cpu().tolist()
                        points = poses.keypoints.xyn.cpu().tolist()
                        confidence = poses.keypoints.conf.cpu().tolist()
                        for obj in objects:
                            if obj['class_name'] != 'person' or not available:
                                continue
                            index = max(available, key=lambda i:box_iou(obj['box'],pose_boxes[i]))
                            if box_iou(obj['box'],pose_boxes[index]) >= .3:
                                obj['keypoints'] = [[x,y,float(c)] for (x,y),c in zip(points[index],confidence[index])]
                                available.remove(index)
                    self.pose.predictor.results = None
                    self.pose.predictor.batch = None
                    self.pose.predictor.dataset = None
                    del poses
                boxes.extend(objects)
                if window.teammate_enabled and not window.human_failed:
                    try:
                        if self.teammate is None:
                            self.prepare_teammate()
                        if window.human_window is None:
                            from edge.teammate_human_monitor import HumanPoseWindow
                            window.human_window = HumanPoseWindow()
                        window.human_candidates, window.human_report = self.teammate.infer(
                            frame, objects, timestamp-window.session_started, window.human_window)
                    except Exception:
                        # A failed optional branch must not imply normal activity or stop other detectors.
                        window.human_window = None
                        window.human_candidates = []
                        window.human_failed = True
                        if self.teammate is not None:
                            try:
                                self.teammate.close()
                            except Exception:
                                pass
                            self.teammate = None
                        window.human_report = {'status': 'Teammate analysis unavailable — stop and restart this camera', 'people': []}
                elif window.teammate_enabled:
                    window.human_report = {'status': 'Teammate analysis unavailable — stop and restart this camera', 'people': []}
            if self.weapon is not None:
                _, weapon_boxes = self.weapon.update(frame, timestamp)
                boxes.extend(weapon_boxes)
            return score, fight, boxes


def encode_preview(frame, boxes, show_camera, zone=None, traffic=None):
    height, width = frame.shape[:2]
    out_width = 640
    out_height = max(1, round(out_width*height/width))
    image = cv2.resize(frame, (out_width, out_height)) if show_camera else np.full((out_height, out_width, 3), (28, 16, 12), dtype=np.uint8)
    if zone:
        left, top, right, bottom = zone['rectangle']
        cv2.rectangle(image,(round(left*out_width),round(top*out_height)),(round(right*out_width),round(bottom*out_height)),(190,70,180),2)
        cv2.putText(image,'Restricted zone',(round(left*out_width),max(16,round(top*out_height)-4)),cv2.FONT_HERSHEY_SIMPLEX,.45,(190,70,180),1)
    if traffic:
        for rectangle, title, color in (
            (traffic['lane'] if traffic['stalled_enabled'] or traffic['wrong_way_enabled'] else None, 'Traffic lane', (0,210,240)),
            (traffic['crowd_zone'] if traffic['crowd_enabled'] else None, 'Crowd area', (230,190,100))):
            if rectangle:
                left, top, right, bottom = rectangle
                cv2.rectangle(image,(round(left*out_width),round(top*out_height)),(round(right*out_width),round(bottom*out_height)),color,2)
                cv2.putText(image,title,(round(left*out_width),max(16,round(top*out_height)+16)),cv2.FONT_HERSHEY_SIMPLEX,.45,color,1)
        if traffic['wrong_way_enabled']:
            left, top, right, bottom = traffic['lane']
            centre = (round((left+right)*out_width/2), round((top+bottom)*out_height/2))
            dx, dy = DIRECTIONS[traffic['direction']]
            cv2.arrowedLine(image,centre,(centre[0]+dx*35,centre[1]+dy*35),(0,210,240),2,tipLength=.3)
    for item in boxes:
        x1, y1, x2, y2 = item['box']
        coordinates = [round(x1*(out_width-1)), round(y1*(out_height-1)), round(x2*(out_width-1)), round(y2*(out_height-1))]
        color = (80,165,255) if item['kind']=='Accident region' else (255,180,80) if item.get('track_id') else (182,220,84)
        cv2.rectangle(image, tuple(coordinates[:2]), tuple(coordinates[2:]), color, 2)
        label = f"{item['class_name']} #{item['track_id']}" if item.get('track_id') else item['kind']
        cv2.putText(image, label, (coordinates[0], max(14, coordinates[1]-5)), cv2.FONT_HERSHEY_SIMPLEX, 0.4, color, 1)
    ok, jpeg = cv2.imencode('.jpg', image)
    return jpeg.tobytes() if ok else None


class CameraWorker:
    def __init__(self, name, source, models, show_camera=False, capture_factory=None, recorder=None, location=None,
                 scene_config=None, scene_recorder=None, weapon_crowd_enabled=False):
        validate_source(source)
        self.name, self.source, self.models = name, source, models
        self.show_camera = show_camera
        self.capture_factory = capture_factory or self.open_capture
        self.recorder = recorder
        self.location = dict(location) if location else None
        self.record_error = None
        self.scene_config = scene_config or {'zone':None,'fall_enabled':False}
        self.scene_rules = SceneRules(self.scene_config['zone'], self.scene_config['fall_enabled'])
        self.traffic_rules = TrafficRules(self.scene_config.get('traffic'))
        self.weapon_crowd_enabled = bool(weapon_crowd_enabled)
        self.weapon_escalation = WeaponCrowdEscalation()
        self.alert_gate = LiveAlertGate()
        self.scene_recorder = scene_recorder
        self.stop_event = threading.Event()
        self.lock = threading.Lock()
        self.window = TemporalWindow()
        self.window.fall_enabled = self.scene_config['fall_enabled']
        self.window.teammate_enabled = self.scene_config.get('teammate_enabled', False)
        self.history = deque(maxlen=240)
        self.started = time.monotonic()
        self.window.session_started = self.started
        self.last_view = self.started
        self.latest = {'status': 'Ready to connect' if models is None else 'Connecting', 'preview': None, 'accident_score': None,
                       'fight_score': None, 'updated_at': None, 'fps': 0, 'boxes': [], 'traffic_report': None,
                       'alerts': [], 'weapon_crowd': None}
        self.thread = threading.Thread(target=self.run, daemon=True, name=f'camera-{name}')

    @staticmethod
    def open_capture(source):
        # Logging controls vary between OpenCV versions; camera opening must not depend on them.
        set_log_level = getattr(cv2, 'setLogLevel', None)
        if callable(set_log_level):
            set_log_level(0)
        os.environ['OPENCV_FFMPEG_LOGLEVEL'] = '-8'
        if isinstance(source, int):
            for backend in (cv2.CAP_DSHOW, cv2.CAP_MSMF, cv2.CAP_ANY):
                capture = cv2.VideoCapture(source, backend)
                if capture.isOpened():
                    return capture
                capture.release()
            raise RuntimeError('Cannot open camera. Close other camera apps, check Windows camera access for desktop apps, and confirm the webcam index.')
        return cv2.VideoCapture(source, cv2.CAP_FFMPEG,
                                [cv2.CAP_PROP_OPEN_TIMEOUT_MSEC, 3000, cv2.CAP_PROP_READ_TIMEOUT_MSEC, 3000])

    def start(self):
        self.thread.start()

    def stop(self):
        self.stop_event.set()
        if self.thread.ident is not None:
            self.thread.join(timeout=0.3)
        else:
            self.latest.update(status='Stopped')

    def snapshot(self):
        with self.lock:
            self.last_view = time.monotonic()
            snapshot = dict(self.latest)
            snapshot['history'] = list(self.history)
            snapshot['summary'] = sample_summary(self.history, self.last_view)
            snapshot['saved_candidates'] = (self.recorder.saved_count if self.recorder else 0) + (self.scene_recorder.saved_count if self.scene_recorder else 0)
            snapshot['record_error'] = self.record_error
            return snapshot

    def run(self):
        capture = None
        try:
            capture = self.capture_factory(self.source)
            if not capture.isOpened():
                raise RuntimeError('Cannot open camera. Check its index, URL, permissions, or whether another app is using it.')
            last_sample = 0
            ticks = deque(maxlen=20)
            while not self.stop_event.is_set() and time.monotonic()-self.last_view < 20:
                ok, frame = capture.read()
                if not ok:
                    raise RuntimeError('Camera disconnected or frames unavailable.')
                now = time.monotonic()
                if now-last_sample < 2.5/8:
                    del frame
                    continue
                last_sample = now
                observed_at = datetime.now(timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')
                accident, fight, boxes = self.models.infer(frame, self.window, now)
                weapon_boxes = ([item for item in boxes if item.get('kind') == 'possible weapon']
                                if self.weapon_crowd_enabled else [])
                if not self.weapon_crowd_enabled:
                    boxes = [item for item in boxes if item.get('kind') != 'possible weapon']
                objects = [item for item in boxes if item.get('track_id')]
                context = scene_context(objects)
                candidates = self.scene_rules.update(now-self.started,objects,(frame.shape[1],frame.shape[0]))
                traffic_candidates, traffic_report = self.traffic_rules.update(now-self.started,objects,(frame.shape[1],frame.shape[0]))
                candidates.extend(traffic_candidates)
                candidates.extend(self.window.human_candidates)
                weapon_crowd = None
                if self.weapon_crowd_enabled:
                    crowd = traffic_report['crowd']
                    weapon_crowd = self.weapon_escalation.update(
                        now, bool(weapon_boxes),
                        crowd['index'] if crowd.get('status') == 'Elevated — needs review' else None,
                        self.traffic_rules.config['crowd_alert_index'])
                    # In the opt-in combined mode, crowd-only candidates stay visible and saved,
                    # but do not sound the weapon escalation alarm without a repeated weapon signal.
                    candidates_for_alarm = [item for item in candidates if item.get('kind') != 'crowd']
                else:
                    candidates_for_alarm = candidates
                alerts = self.alert_gate.update(now, self.name, accident, fight, candidates_for_alarm)
                if weapon_crowd and weapon_crowd['alarm']:
                    self.alert_gate.emit(now, self.name,
                        'Possible weapon with sustained crowd disturbance — needs review')
                    alerts = list(self.alert_gate.alerts)
                preview = encode_preview(frame, boxes, self.show_camera,self.scene_config['zone'], self.traffic_rules.config)
                source_size = (frame.shape[1], frame.shape[0])
                del frame
                if self.scene_recorder is not None:
                    try:
                        for candidate in candidates:
                            self.scene_recorder.save(candidate,observed_at,source_size)
                    except Exception:
                        self.record_error = 'A scene candidate could not be saved. Check storage access.'
                if self.recorder is not None:
                    try:
                        self.recorder.record(time_seconds=now-self.started, observed_at_utc=observed_at,
                                             accident_score=accident, fight_score=fight, boxes=boxes, source_size=source_size)
                    except Exception:
                        self.record_error = 'A candidate could not be saved. Check storage access and available disk space.'
                ticks.append(time.monotonic())
                fps = (len(ticks)-1)/(ticks[-1]-ticks[0]) if len(ticks)>1 and ticks[-1]>ticks[0] else 0
                with self.lock:
                    self.history.append({'clock': now, 'elapsed_seconds': now-self.started,
                                         'accident_score': accident, 'fight_score': fight,
                                         'possible_weapon_score': max((b['score'] for b in weapon_boxes), default=None),
                                         **{kind+'_index': traffic_report[kind]['index'] for kind in ('stalled','wrong_way','crowd')}})
                    self.latest = {'status': 'Monitoring', 'preview': preview, 'accident_score': accident,
                                   'fight_score': fight, 'updated_at': time.monotonic(), 'fps': fps, 'boxes': boxes,
                                   'scene_context':context, 'scene_candidates':candidates, 'traffic_report':traffic_report, 'alerts':alerts,
                                   'human_report': self.window.human_report, 'weapon_crowd': weapon_crowd}
        except Exception as error:
            # Do not expose stream URLs, credentials, or low-level backend error text.
            message = str(error) if isinstance(error, RuntimeError) and str(error).startswith(('Cannot open camera.', 'Camera disconnected')) else 'Inference or camera read failed. Stop and reconnect the camera.'
            with self.lock:
                self.latest.update(status=message, preview=None, accident_score=None, fight_score=None,scene_context=None,
                                   scene_candidates=[],traffic_report=None,alerts=[],human_report=None,weapon_crowd=None)
        finally:
            if capture is not None:
                capture.release()
            if self.recorder is not None:
                try:
                    self.recorder.flush('camera stopped or disconnected')
                except Exception:
                    self.record_error = 'A candidate could not be saved. Check storage access and available disk space.'
            if self.stop_event.is_set() or time.monotonic()-self.last_view >= 20:
                with self.lock:
                    self.latest.update(status='Stopped', preview=None, accident_score=None, fight_score=None,scene_context=None,scene_candidates=[],traffic_report=None,alerts=[],human_report=None)


class CameraHub:
    def __init__(self):
        self.workers = {}
        self.models = None
        self.database = Path(os.environ.get('ROAD_DEMO_DATABASE', str(ROOT/'storage/incidents.sqlite3')))

    def add(self, name, source, show_camera=False):
        validate_source(source)
        name = name.strip()
        if not name or len(name)>40:
            raise ValueError('Enter a camera name of 1 to 40 characters.')
        if name in self.workers:
            raise ValueError('This camera name already exists. Remove it or use another name.')
        if any(worker.source == source for worker in self.workers.values()):
            raise ValueError('This camera source has already been added.')
        if len(self.workers)>=4:
            raise ValueError('This prototype supports at most four configured cameras.')
        location = get_camera_location(self.database, name)
        self.workers[name] = CameraWorker(name, source, None, show_camera, location=location,scene_config=get_scene_config(self.database,name))

    def set_scene_config(self,name,zone=None,fall_enabled=False,traffic=None,teammate_enabled=None):
        worker = self.workers[name]
        if worker.thread.is_alive():
            raise ValueError('Stop the camera before changing its scene rules.')
        worker.scene_config = save_scene_config(self.database,name,zone,fall_enabled,traffic,teammate_enabled)
        worker.scene_rules = SceneRules(worker.scene_config['zone'],worker.scene_config['fall_enabled'])
        worker.traffic_rules = TrafficRules(worker.scene_config.get('traffic'))
        worker.window.fall_enabled = fall_enabled
        worker.window.teammate_enabled = worker.scene_config.get('teammate_enabled', False)

    def set_location(self, name, label, latitude=None, longitude=None):
        worker = self.workers[name]
        if worker.thread.is_alive():
            raise ValueError('Stop the camera before changing its location.')
        worker.location = save_camera_location(self.database, name, label, latitude, longitude)

    def prepare_models(self, weapon_crowd_enabled=False):
        if self.models is None:
            self.models = LiveModels()
        if weapon_crowd_enabled:
            self.models.enable_weapon()
        return self.models

    def start(self, name, weapon_crowd_enabled=False):
        old = self.workers[name]
        if old.thread.is_alive():
            return
        if weapon_crowd_enabled and not old.traffic_rules.config['crowd_enabled']:
            raise ValueError('Enable crowd monitoring and confirm a fixed camera in the highway/crowd settings first.')
        models = self.prepare_models(weapon_crowd_enabled)
        if old.scene_config.get('teammate_enabled', False):
            models.prepare_teammate()
        recorder = LiveIncidentRecorder(ROOT, self.database, old.name, models.versions, location=old.location)
        scene_recorder = SceneEventRecorder(ROOT,self.database,old.name,models.versions,old.location,old.scene_config)
        worker = CameraWorker(old.name, old.source, models, old.show_camera, recorder=recorder, location=old.location,
            scene_config=old.scene_config,scene_recorder=scene_recorder,
            weapon_crowd_enabled=weapon_crowd_enabled)
        self.workers[name] = worker
        worker.start()

    def stop(self, name):
        self.workers[name].stop()

    def remove(self, name):
        worker = self.workers[name]
        worker.stop()
        if worker.thread.is_alive():
            raise ValueError('Camera is stopping. Wait a moment before removing it.')
        del self.workers[name]
