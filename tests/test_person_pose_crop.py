from unittest.mock import Mock, patch
import unittest

import numpy as np

from edge.compare_teammate_crops import interval_bounds, crop_matches, replay_interval
from edge.teammate_human_monitor import match_movenet_people
from edge.teammate_pose_model import normalize_pose_batch
from shared.person_pose_crop import padded_transform, person_crop_rectangle, project_crop_result, reject_duplicate_crop_poses


class PersonPoseCropTests(unittest.TestCase):
    def test_projecting_different_crops_preserves_source_motion_and_normalization(self):
        size = (1280, 720)
        points = np.tile([620., 350.], (17, 1))
        points[5], points[6], points[11], points[12] = [570., 210.], [660., 210.], [585., 350.], [645., 350.]
        results = []
        for rectangle in ((400, 120, 800, 620), (350, 80, 850, 700)):
            x0, y0, x1, y1 = rectangle
            transform = padded_transform(x1-x0, y1-y0)
            local = (points-[x0, y0])/[x1-x0, y1-y0]
            padded = (local*[transform['resized_width'], transform['resized_height']]+
                      [transform['left'], transform['top']])/256
            row = np.zeros(56, dtype=np.float32)
            row[:51] = np.column_stack((padded[:, 1], padded[:, 0], np.full(17, .9))).flatten()
            box = (np.array([[550., 180.], [700., 500.]])-[x0, y0])/[x1-x0, y1-y0]
            box = (box*[transform['resized_width'], transform['resized_height']]+
                   [transform['left'], transform['top']])/256
            row[51:] = [box[0, 1], box[0, 0], box[1, 1], box[1, 0], .95]
            projected = project_crop_result({'people': [row.tolist()], 'transform': transform, 'inference_ms': 1.}, rectangle, size)
            person = {'class_name': 'person', 'track_id': 'p1', 'box': [550/1280, 180/720, 700/1280, 500/720]}
            matched = match_movenet_people(projected, [person])
            self.assertIn('p1', matched)
            results.append(matched['p1'])
        full = padded_transform(*size)
        expected = (points/size*[full['resized_width'], full['resized_height']]+[full['left'], full['top']])/256
        np.testing.assert_allclose(results[0][:, :2], expected, atol=1e-7)
        np.testing.assert_allclose(results[0], results[1], atol=1e-7)
        batches = [normalize_pose_batch(np.tile(pose[None, None], (1, 30, 1, 1))) for pose in results]
        np.testing.assert_allclose(batches[0], batches[1], atol=2e-6)
        np.testing.assert_allclose(results[0][:, 2], .9)

    def test_boundary_crop_does_not_add_pixels_and_small_target_remains_unavailable(self):
        rectangle = person_crop_rectangle([0., 0., .1, .3], (1280, 720))
        self.assertEqual(rectangle[:2], (0, 0))
        self.assertLessEqual(rectangle[2], 1280)
        self.assertLessEqual(rectangle[3], 720)
        self.assertIsNone(person_crop_rectangle([.1, .1, .105, .11], (1280, 720)))
        with self.assertRaises(ValueError):
            person_crop_rectangle([float('nan'), 0., .5, .5], (1280, 720))

    def test_near_identical_poses_reject_both_ids_without_merging_distinct_people(self):
        pose = np.full((17, 3), .5, dtype=np.float32)
        pose[:, 2] = .9
        distant = pose.copy()
        distant[:, 0] += .2
        matched, rejected = reject_duplicate_crop_poses({'a': pose, 'b': pose.copy(), 'c': distant})
        self.assertEqual(rejected, ['a', 'b'])
        self.assertEqual(list(matched), ['c'])

    def test_crop_cannot_invent_target_identity_when_only_another_person_matches(self):
        extractor = Mock()
        extractor.infer.return_value = {}
        target = {'class_name': 'person', 'track_id': 'target', 'score': .9, 'box': [.2, .1, .5, .9]}
        with patch('edge.compare_teammate_crops.project_crop_result', return_value={}), \
             patch('edge.compare_teammate_crops.match_movenet_people', return_value={'other': np.zeros((17, 3))}), \
             patch('edge.compare_teammate_crops.explain_pose_matches', return_value={}):
            matched, reasons, cache = crop_matches(np.zeros((100, 100, 3), dtype=np.uint8), [target], extractor)
        self.assertFalse(matched)
        self.assertEqual(reasons['target_without_accepted_pose'], 1)
        self.assertEqual(cache[0]['target_track_id'], 'target')

    def test_interval_bounds_and_failed_decode_do_not_become_quiet_success(self):
        self.assertEqual(interval_bounds({'start': 205.5, 'end': 216.}, 30., 7874), (6165, 6480))
        with self.assertRaises(ValueError):
            interval_bounds({'start': 205.5, 'end': 300.}, 30., 7874)
        capture = Mock()
        capture.isOpened.return_value = True
        capture.get.side_effect = lambda key: 25. if key == 5 else 100
        capture.read.return_value = (False, None)
        with patch('edge.compare_teammate_crops.sha256_file', return_value='expected'), \
             patch('edge.compare_teammate_crops.cv2.VideoCapture', return_value=capture):
            with self.assertRaisesRegex(ValueError, 'decoding stopped'):
                replay_interval({'start': 0., 'end': None}, {'path': 'sample.mp4', 'source_sha256': 'expected'}, Mock(), Mock(), Mock(), 'cpu')
        capture.release.assert_called_once()


if __name__ == '__main__':
    unittest.main()
