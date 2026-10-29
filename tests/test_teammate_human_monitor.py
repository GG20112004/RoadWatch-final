import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import numpy as np
from PIL import Image

from edge.teammate_human_monitor import HumanPoseWindow, POLICY, match_movenet_people
from edge.live_monitor import CameraWorker
from shared.alert_policy import LiveAlertGate
from shared.incidents import sha256_file
from shared.review import list_incidents
from shared.scene_config import save_scene_config, get_scene_config
from shared.scene_events import SceneEventRecorder


def person(key='1:1', box=None, label='person'):
    # Match the actual SceneTracker schema, including the preview's box kind.
    return {'track_id': key, 'box': box or [.2, .1, .6, .9], 'kind': 'Tracked object', 'class_name': label, 'score': .9}


def pose():
    values = np.full((17, 3), .5, dtype=np.float32)
    values[:, 2] = .9
    values[5, 0], values[6, 0] = .4, .6
    return values


class Classifier:
    classes = ['normal', 'fighting', 'fall']
    def __init__(self, scores=(.05, .9, .05)):
        self.scores = scores
        self.calls = []
    def predict_normalized(self, values):
        self.calls.append(values.copy())
        return np.tile(self.scores, (len(values), 1))


def fill(window, model, count=30, start=0., key='1:1'):
    last = None
    for index in range(count):
        last = window.update(start + index * .3, {key: pose()}, [person(key)], model)
    return last


class HumanWindowTests(unittest.TestCase):
    def test_warmup_confirmation_deduplication_and_normal_rearm(self):
        window, model = HumanPoseWindow(), Classifier()
        candidates, report = fill(window, model, 29)
        self.assertFalse(model.calls)
        self.assertEqual(report['people'][0]['frames'], 29)
        candidates, report = window.update(8.7, {'1:1': pose()}, [person()], model)
        self.assertFalse(candidates)
        self.assertIsNone(report['measured_accuracy'])
        candidates, _ = window.update(9., {'1:1': pose()}, [person()], model)
        self.assertEqual(len(candidates), 1)
        self.assertEqual(candidates[0]['kind'], 'fight')
        self.assertEqual(candidates[0]['sample_count'], 31)
        self.assertEqual(candidates[0]['start'], 0.)
        self.assertFalse(window.update(9.3, {'1:1': pose()}, [person()], model)[0])
        model.scores = (.9, .05, .05)
        fill(window, model, 2, 9.6)
        model.scores = (.05, .9, .05)
        self.assertEqual(len(fill(window, model, 2, 10.2)[0]), 1)

    def test_missing_pose_gap_and_changed_identity_reset_warmup(self):
        for change in ('missing', 'gap', 'identity'):
            window, model = HumanPoseWindow(), Classifier()
            fill(window, model, 29)
            if change == 'missing':
                window.update(8.7, {}, [person()], model)
                _, report = window.update(9., {'1:1': pose()}, [person()], model)
            elif change == 'gap':
                _, report = window.update(10., {'1:1': pose()}, [person()], model)
            else:
                _, report = window.update(8.7, {'1:2': pose()}, [person('1:2')], model)
            self.assertEqual(report['people'][0]['frames'], 1, change)
            self.assertFalse(model.calls, change)

    def test_histories_are_per_person_and_per_camera(self):
        first, second, model = HumanPoseWindow(), HumanPoseWindow(), Classifier()
        fill(first, model, 29)
        _, report = second.update(8.7, {'1:1': pose()}, [person()], model)
        self.assertEqual(report['people'][0]['frames'], 1)
        _, report = first.update(8.7, {'1:1': pose(), '1:2': pose()}, [person(), person('1:2')], model)
        self.assertEqual({row['track_id']: row['frames'] for row in report['people']}, {'1:1': 30, '1:2': 1})
        self.assertEqual(model.calls[-1].shape, (1, 30, 17, 3))

    def test_below_threshold_does_not_create_candidate_and_fall_routes_separately(self):
        self.assertFalse(fill(HumanPoseWindow(), Classifier((.1, .79, .11)), 34)[0])
        candidates, _ = fill(HumanPoseWindow(), Classifier((.05, .05, .9)), 31)
        self.assertEqual(candidates[0]['kind'], 'fall')
        self.assertEqual(candidates[0]['policy'], POLICY)

    def test_timestamps_reject_backward_nonfinite_and_negative(self):
        window, model = HumanPoseWindow(), Classifier()
        window.update(1., {}, [], model)
        for timestamp in (1., .9, float('nan'), float('inf'), -1.):
            with self.assertRaises(ValueError):
                window.update(timestamp, {}, [], model)

    def test_person_without_usable_pose_is_reported_as_unknown(self):
        _, report = HumanPoseWindow().update(0., {}, [person()], Classifier())
        self.assertEqual(report['people'][0]['frames'], 0)
        self.assertIsNone(report['people'][0]['scores'])
        self.assertIn('Missing', report['people'][0]['pose_status'])


class PoseMatchingTests(unittest.TestCase):
    def result(self, confidence=.9):
        raw = pose()[:, [1, 0, 2]].flatten().tolist()
        raw = raw + [(56 + .1 * 144) / 256, .2, (56 + .9 * 144) / 256, .6, confidence]
        return {'people': [raw], 'transform': {'left': 0, 'top': 56, 'resized_width': 256, 'resized_height': 144}}

    def test_unpads_boxes_for_matching_but_preserves_training_keypoints(self):
        matched = match_movenet_people(self.result(), [person(), person('vehicle', label='car')])
        self.assertEqual(list(matched), ['1:1'])
        np.testing.assert_allclose(matched['1:1'], pose())

    def test_low_quality_overlapping_tracks_and_duplicate_poses_are_rejected(self):
        self.assertFalse(match_movenet_people(self.result(.1), [person()]))
        self.assertFalse(match_movenet_people(self.result(), [person(), person('1:2')]))
        duplicate = self.result()
        duplicate['people'] *= 2
        self.assertFalse(match_movenet_people(duplicate, [person()]))
        weak = self.result()
        weak['people'][0][5 * 3 + 2] = .1
        self.assertFalse(match_movenet_people(weak, [person()]))


class IntegrationTests(unittest.TestCase):
    def test_camera_worker_routes_teammate_candidate_and_clears_failed_preview(self):
        candidates, _ = fill(HumanPoseWindow(), Classifier(), 31)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            db = root / 'test.sqlite3'
            recorder = SceneEventRecorder(root, db, 'Test', {'teammate': 'checkpoint'}, mode='generated numeric replay')
            clock, calls = [0.], [0]
            frame = np.zeros((90, 160, 3), dtype=np.uint8)
            capture = Mock()
            capture.isOpened.return_value = True
            reads = iter([(True, frame), (True, frame), (False, None)])
            def read():
                clock[0] += .4
                return next(reads)
            def infer(frame, window, timestamp):
                calls[0] += 1
                window.human_candidates = candidates if calls[0] == 2 else []
                window.human_report = {'status': 'Scoring', 'people': []}
                return 0., 0., [person()]
            capture.read.side_effect = read
            models = Mock()
            models.infer.side_effect = infer
            with patch('edge.live_monitor.time.monotonic', side_effect=lambda: clock[0]):
                worker = CameraWorker('Test', 0, models, capture_factory=lambda _: capture,
                    scene_config={'zone': None, 'fall_enabled': False, 'teammate_enabled': True}, scene_recorder=recorder)
                worker.start()
                worker.thread.join(timeout=3)
                self.assertFalse(worker.thread.is_alive())
                snapshot = worker.snapshot()
            self.assertEqual(snapshot['saved_candidates'], 1)
            self.assertIsNone(snapshot['human_report'])
            self.assertEqual(list_incidents(db)[0]['incident_type'], 'Suspected fight')
            capture.release.assert_called_once()

    def test_opt_in_survives_other_config_saves_and_is_camera_specific(self):
        with tempfile.TemporaryDirectory() as directory:
            db = Path(directory) / 'test.sqlite3'
            self.assertFalse(get_scene_config(db, 'Laptop').get('teammate_enabled', False))
            save_scene_config(db, 'Laptop', None, teammate_enabled=True)
            save_scene_config(db, 'Laptop', None, fall_enabled=True)
            self.assertTrue(get_scene_config(db, 'Laptop')['teammate_enabled'])
            self.assertFalse(get_scene_config(db, 'Other').get('teammate_enabled', False))
            with self.assertRaises(ValueError):
                save_scene_config(db, 'Laptop', None, teammate_enabled='yes')

    def test_confirmed_model_candidate_reaches_alarm_hashed_evidence_and_queue(self):
        candidates, _ = fill(HumanPoseWindow(), Classifier(), 31)
        alerts = LiveAlertGate().update(9., 'Test', 0., 0., candidates)
        self.assertEqual(alerts[0]['category'], 'fight candidate')
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            recorder = SceneEventRecorder(root, root / 'test.sqlite3', 'Test', {'teammate': 'pinned-checkpoint'}, mode='generated numeric replay')
            event = recorder.save(candidates[0], '2026-10-11T00:00:00Z', (640, 360))
            recorder.save(candidates[0], '2026-10-11T00:00:00Z', (640, 360))
            self.assertEqual(len(list_incidents(root / 'test.sqlite3')), 1)
            self.assertEqual(event['incident_type'], 'Suspected fight')
            self.assertAlmostEqual(event['maximum_model_score'], .9)
            self.assertIn('not measured accuracy', event['score_meaning'])
            self.assertEqual(sha256_file(root / event['evidence']['path']), event['evidence']['sha256'])
            with Image.open(root / event['evidence']['path']) as image:
                self.assertTrue(set(image.convert('RGB').get_flattened_data()) <= {(12, 16, 28), (84, 220, 182)})


if __name__ == '__main__':
    unittest.main()
