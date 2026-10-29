from collections import deque
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import numpy as np

from edge.compare_teammate_cadence import explain_pose_matches, history_resets, sampling_stride, replay
from edge.teammate_human_monitor import match_movenet_people


class TeammateCadenceTests(unittest.TestCase):
    def test_exact_stride_not_rounded_ten_fps(self):
        self.assertEqual(sampling_stride(25, 'script-default-stride3'), 3)
        self.assertEqual(sampling_stride(25, 'current-3.2fps'), 8)
        self.assertAlmostEqual(25/sampling_stride(25, 'script-default-stride3'), 8.3333333333)
        with self.assertRaises(ValueError):
            sampling_stride(float('nan'), 'current-3.2fps')

    def test_competing_poses_and_low_hip_explain_rejection_without_accepting_bad_matches(self):
        row = np.zeros(56, dtype=np.float32)
        row[:51] = np.tile([.5, .5, .9], 17)
        row[51:] = [.1, .1, .9, .9, .9]
        person = {'class_name': 'person', 'box': [.1, .1, .9, .9], 'track_id': 'p1'}
        result = {'transform': {'resized_width': 256, 'resized_height': 256, 'left': 0, 'top': 0},
                  'people': [row.tolist(), row.tolist()]}
        matched = match_movenet_people(result, [person])
        self.assertEqual(explain_pose_matches(result, [person], matched), {'competing_poses_for_track': 2})
        low_hip = row.copy()
        low_hip[11*3+2] = .1
        result['people'] = [low_hip.tolist()]
        self.assertEqual(explain_pose_matches(result, [person], {}), {'missing_reliable_shoulder_or_hip': 1})
        with self.assertRaises(ValueError):
            explain_pose_matches(result, [person], {'p1': np.zeros((17, 3))})

    def test_reset_reason_separates_pose_loss_from_missing_track_and_gap(self):
        window = SimpleNamespace(last_time=1., tracks={
            'present': {'samples': deque([1])}, 'lost': {'samples': deque([1])},
            'empty': {'samples': deque()}})
        objects = [{'class_name': 'person', 'track_id': 'present'}]
        self.assertEqual(history_resets(window, 1.3, {}, objects),
                         {'pose_rejected_on_present_track': 1, 'track_not_returned': 1})
        self.assertEqual(history_resets(window, 2., {}, objects), {'sampling_gap': 2})

    def test_truncated_cadence_replay_releases_capture_without_quiet_result(self):
        capture = Mock()
        capture.isOpened.return_value = True
        capture.get.side_effect = lambda key: 25 if key == 5 else 100
        capture.read.return_value = (False, None)
        with patch('edge.compare_teammate_cadence.sha256_file', return_value='expected'), \
             patch('edge.compare_teammate_cadence.cv2.VideoCapture', return_value=capture):
            with self.assertRaisesRegex(ValueError, 'Incomplete decoding'):
                replay({'path': 'example.mp4', 'source_sha256': 'expected'}, Mock(), 'script-default-stride3')
        capture.release.assert_called_once()


if __name__ == '__main__':
    unittest.main()
