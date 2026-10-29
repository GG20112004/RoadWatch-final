import unittest
from unittest.mock import Mock, patch

from edge.compare_crowd_motion_burst import features
from shared.motion_burst import MotionBurst


class MotionBurstTests(unittest.TestCase):
    def test_transient_motion_missing_flow_and_small_group_do_not_confirm(self):
        for interruptions in (None, 0., 'small group'):
            with self.subTest(interruption=interruptions):
                rule = MotionBurst(1.)
                events = []
                for time in (0., .2, .4, .6, .8, 1.):
                    speed = interruptions if time == .4 and interruptions != 'small group' else 2.
                    people = 7 if time == .4 and interruptions == 'small group' else 8
                    events.append(rule.update(time, speed, people))
                self.assertFalse(any(events))

    def test_sustained_burst_confirms_once_and_a_cleared_episode_rearms(self):
        rule = MotionBurst(1.)
        events = [rule.update(t/10, 2., 8) for t in range(21)]
        self.assertEqual(sum(e is not None for e in events), 1)
        self.assertAlmostEqual(next(e['confirmed_at'] for e in events if e), .6)
        for t in range(21, 53):
            self.assertIsNone(rule.update(t/10, .1, 8))
        events = [rule.update(t/10, 2., 8) for t in range(53, 65)]
        self.assertEqual(sum(e is not None for e in events), 1)

    def test_sampling_gap_cannot_complete_prior_burst_and_invalid_values_fail(self):
        rule = MotionBurst(1.)
        self.assertIsNone(rule.update(0., 2., 8))
        self.assertIsNone(rule.update(.3, 2., 8))
        self.assertIsNone(rule.update(1.1, 2., 8))
        self.assertIsNone(rule.update(1.4, 2., 8))
        self.assertIsNotNone(rule.update(1.8, 2., 8))
        with self.assertRaises(ValueError):
            rule.update(1.8, 2., 8)
        with self.assertRaises(ValueError):
            rule.update(2., float('inf'), 8)
        with self.assertRaises(ValueError):
            MotionBurst(0)

    def test_unreadable_flow_input_releases_capture_and_cannot_score_as_quiet(self):
        capture = Mock()
        capture.isOpened.return_value = False
        capture.get.return_value = 30.
        with patch('edge.compare_crowd_motion_burst.sha256_file', return_value='expected'), \
             patch('edge.compare_crowd_motion_burst.cv2.VideoCapture', return_value=capture):
            with self.assertRaisesRegex(ValueError, 'readable video'):
                features({'path':'dummy.mp4', 'source_sha256':'expected'}, {'samples':[]})
        capture.release.assert_called_once()
