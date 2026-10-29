import unittest
from pathlib import Path
import tempfile
from unittest.mock import Mock, patch
import numpy as np

from edge.live_monitor import CameraHub, CameraWorker, TemporalWindow, sample_summary
from shared.live_incidents import LiveIncidentRecorder
from shared.review import list_incidents


class LiveMonitorTests(unittest.TestCase):
    def test_worker_scores_flow_into_saved_candidates_and_release_capture(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            database = root/'storage/incidents.sqlite3'
            recorder = LiveIncidentRecorder(root, database, 'Test camera', {'accident':'test', 'fight':'test'})
            clock = [0.0]
            frame = np.full((90,160,3), (17,37,91), dtype=np.uint8)
            boxes = [{'box': (0.1,0.1,0.8,0.8), 'kind':'Accident region'}]
            models = Mock()
            models.infer.side_effect = [(0.7,0,boxes), (0.8,0,boxes), (0,0,[])]
            capture = Mock()
            capture.isOpened.return_value = True
            reads = iter([(True,frame), (True,frame), (True,frame), (False,None)])
            def read():
                clock[0] += 0.4
                return next(reads)
            capture.read.side_effect = read
            with patch('edge.live_monitor.time.monotonic', side_effect=lambda: clock[0]):
                worker = CameraWorker('Test camera', 0, models, show_camera=True,
                                      capture_factory=lambda source: capture, recorder=recorder)
                worker.start()
                worker.thread.join(timeout=3)
                self.assertFalse(worker.thread.is_alive())
                state = worker.snapshot()
            self.assertEqual(models.infer.call_count, 3)
            self.assertEqual(state['saved_candidates'], 1)
            self.assertIsNone(state['record_error'])
            self.assertEqual(len(list_incidents(database)), 1)
            capture.release.assert_called_once()

    def test_camera_opens_when_optional_logging_api_is_missing(self):
        capture = Mock()
        with patch('edge.live_monitor.cv2.setLogLevel', None, create=True), patch('edge.live_monitor.cv2.VideoCapture', return_value=capture) as open_camera:
            self.assertIs(CameraWorker.open_capture(0), capture)
            open_camera.assert_called_once()

    def test_unavailable_camera_backend_is_released_before_fallback(self):
        unavailable, available = Mock(), Mock()
        unavailable.isOpened.return_value = False
        available.isOpened.return_value = True
        with patch('edge.live_monitor.cv2.VideoCapture', side_effect=[unavailable, available]):
            self.assertIs(CameraWorker.open_capture(0), available)
        unavailable.release.assert_called_once()
        available.release.assert_not_called()

    def test_all_failed_camera_backends_release_the_device(self):
        captures = [Mock() for _ in range(3)]
        for capture in captures:
            capture.isOpened.return_value = False
        with patch('edge.live_monitor.cv2.VideoCapture', side_effect=captures):
            with self.assertRaisesRegex(RuntimeError, 'Cannot open camera'):
                CameraWorker.open_capture(0)
        for capture in captures:
            capture.release.assert_called_once()

    def test_continuous_features_and_gap_recovery(self):
        window = TemporalWindow(size=3, max_gap=0.7)
        feature = np.zeros((2, 2), dtype=np.float32)
        self.assertIsNone(window.append(0, feature))
        self.assertIsNone(window.append(0.3, feature))
        self.assertEqual(window.append(0.6, feature).shape, (1,3,2,2))
        self.assertIsNone(window.append(2, feature))
        self.assertIsNone(window.append(2.3, feature))
        self.assertIsNotNone(window.append(2.6, feature))

    def test_each_camera_has_separate_state_and_duplicates_rejected(self):
        hub = CameraHub()
        hub.add('A', 0)
        hub.add('B', 1)
        self.assertIsNot(hub.workers['A'].window, hub.workers['B'].window)
        self.assertFalse(hub.workers['A'].thread.is_alive())
        with self.assertRaises(ValueError):
            hub.add('C', 0)
        with self.assertRaises(ValueError):
            hub.add('Bad URL', 'file:///secret')
        hub.remove('A')
        self.assertNotIn('A', hub.workers)

    def test_unknown_samples_do_not_become_normal(self):
        history = [{'clock': 0, 'accident_score':0, 'fight_score':0},
                   {'clock': 10, 'accident_score':0.7, 'fight_score':None},
                   {'clock': 11, 'accident_score':0.7, 'fight_score':0.9},
                   {'clock': 12, 'accident_score':0.2, 'fight_score':0.1}]
        summary = sample_summary(history, 70)
        self.assertEqual(summary['valid_samples'],2)
        self.assertEqual(summary['insufficient_samples'],1)
        self.assertEqual(summary['flagged_share'],0.5)
