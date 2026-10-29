import tempfile
from pathlib import Path
import unittest

from shared.incidents import group_candidates, make_events, persist_events


class IncidentTests(unittest.TestCase):
    def group(self, scores):
        return group_candidates([{'time_seconds': index * 0.2, 'score': score} for index, score in enumerate(scores)], 0.6, 0.2)

    def test_adjacent_detections_become_one_event(self):
        self.assertEqual(len(self.group([0.7, 0.8, 0.65, 0.1])), 1)

    def test_negative_or_unknown_breaks_event(self):
        for separator in (None, 0.1):
            self.assertEqual(len(self.group([0.7, separator, 0.8])), 2)

    def test_time_gap_cannot_create_continuity(self):
        rows = [{'time_seconds': 0, 'score': 0.8}, {'time_seconds': 2, 'score': 0.8}]
        self.assertEqual(len(group_candidates(rows, 0.6, 0.2)), 2)

    def test_strict_threshold_preserves_fight_rule(self):
        rows = [{'time_seconds': 0, 'score': 0.8}]
        self.assertEqual(group_candidates(rows, 0.8, 0.2, strict=True), [])

    def test_no_candidates_produces_no_event(self):
        self.assertEqual(self.group([None, 0.1, 0.5]), [])

    def test_invalid_scores_and_time_order_rejected(self):
        for rows in ([{'time_seconds': 0, 'score': float('nan')}],
                     [{'time_seconds': 1, 'score': 0.7}, {'time_seconds': 0, 'score': 0.7}]):
            with self.assertRaises(ValueError):
                group_candidates(rows, 0.6, 0.2)

    def test_retry_does_not_duplicate_and_sources_stay_separate(self):
        def events(source_hash):
            return make_events([{'time_seconds': 0, 'score': 0.8}], incident_type='Suspected accident',
                               source='demo.mp4', source_sha256=source_hash, camera_id='REPLAY', model_version='test',
                               threshold=0.6, expected_interval=0.2, evidence={})
        with tempfile.TemporaryDirectory() as directory:
            db = Path(directory) / 'incidents.sqlite3'
            self.assertEqual(persist_events(db, events('A')), (1, 1))
            self.assertEqual(persist_events(db, events('A')), (0, 1))
            self.assertEqual(persist_events(db, events('B')), (1, 2))


if __name__ == '__main__':
    unittest.main()
