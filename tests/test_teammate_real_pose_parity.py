import unittest
from unittest.mock import Mock

import numpy as np

from edge.check_teammate_real_pose_parity import representative_cases, training_normalizer
from edge.teammate_pose_model import normalize_pose_batch


class RealPoseParityTests(unittest.TestCase):
    def test_inspected_training_function_preserves_input_and_matches_normalization(self):
        pose = np.full((1, 30, 17, 3), .5, dtype=np.float32)
        pose[..., 2] = .9
        pose[:, :, 5, 0], pose[:, :, 6, 0] = .4, .6
        original = pose.copy()
        upstream = training_normalizer()(pose)
        np.testing.assert_array_equal(pose, original)
        np.testing.assert_allclose(upstream, normalize_pose_batch(pose), atol=1e-6)
        np.testing.assert_array_equal(upstream[..., 2], original[..., 2])

    def test_cached_window_selection_keeps_actual_person_history_and_rejects_count_mismatch(self):
        row = np.zeros(56, dtype=np.float32)
        points = np.full((17, 3), .5, dtype=np.float32)
        points[:, 2] = .9
        points[5, 1], points[6, 1] = .4, .6
        row[:51] = points.flatten()
        row[51:] = [.1, .1, .9, .9, .9]
        result = {'transform': {'left': 0, 'top': 0, 'resized_width': 256, 'resized_height': 256}, 'people': [row.tolist()]}
        person = {'class_name': 'person', 'track_id': 'p1', 'box': [.1, .1, .9, .9]}
        cached = {'intervals': [{'interval_id': 'sample', 'samples': [
            {'time_seconds': index*.1, 'objects': [person], 'full_frame_result': result,
             'crop_results': [{'target_track_id': 'p1', 'projected_result': result}]}
            for index in range(31)]}]}
        report = {'rows': [{'interval_id': 'sample', 'variant': mode, 'scored_person_windows': 2}
                           for mode in ('full-frame', 'person-crops')]}
        classifier = Mock()
        classifier.classes = ('normal', 'fighting', 'fall')
        classifier.predict_normalized.return_value = np.array([[.9, .05, .05]])
        cases = representative_cases(cached, classifier, report)
        self.assertEqual(len(cases), 4)
        self.assertTrue(all(case['track_id'] == 'p1' and len(case['raw_poses']) == 30 for case in cases))
        self.assertEqual([round(case['source_time_seconds'], 1) for case in cases], [2.9, 3., 2.9, 3.])
        report['rows'][0]['scored_person_windows'] = 3
        with self.assertRaisesRegex(ValueError, 'does not reproduce'):
            representative_cases(cached, classifier, report)


if __name__ == '__main__':
    unittest.main()
