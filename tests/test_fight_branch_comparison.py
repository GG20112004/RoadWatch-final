from copy import deepcopy
import unittest

from shared.fight_branch_comparison import paired_row


def fixture():
    clip = {'id': 'demo', 'source_sha256': 'source', 'source_group': 'original',
            'split': 'development', 'labels': {'fight': True}}
    detector = {**deepcopy(clip), 'status': 'complete', 'predictions': {'fight': True},
                'samples': [{'video_time_seconds': 0., 'fight': .9}, {'video_time_seconds': .3, 'fight': .9}]}
    human = {**deepcopy(clip), 'status': 'complete', 'predictions': {'fight': None}, 'sampling_fps': 3.333,
             'scored_person_windows': 0, 'candidates': [],
             'samples': [{'time_seconds': 0., 'people': []}, {'time_seconds': .3, 'people': []}]}
    return clip, detector, human


class FightBranchComparisonTests(unittest.TestCase):
    def test_unavailable_pose_does_not_veto_candidate_or_become_normal(self):
        row = paired_row(*fixture())
        self.assertIsNone(row['teammate_candidate'])
        self.assertTrue(row['teammate_unavailable'])
        self.assertTrue(row['any_branch_candidate'])
        self.assertEqual(row['candidate_contributors'], ['Existing fight detector'])
        self.assertEqual(row['detector_first_confirmation_seconds'], .3)

    def test_changed_source_or_misaligned_clock_cannot_be_compared(self):
        for mismatch in ('source', 'time'):
            clip, detector, human = fixture()
            if mismatch == 'source':
                human['source_sha256'] = 'different'
            else:
                human['samples'][1]['time_seconds'] = .4
            with self.assertRaises(ValueError):
                paired_row(clip, detector, human)

    def test_inconsistent_cached_claim_and_sampling_gap_cannot_create_hit(self):
        clip, detector, human = fixture()
        detector['samples'][1]['fight'] = .1
        with self.assertRaisesRegex(ValueError, 'do not reproduce'):
            paired_row(clip, detector, human)
        clip, detector, human = fixture()
        detector['samples'][1]['video_time_seconds'] = 1.
        human['samples'][1]['time_seconds'] = 1.
        with self.assertRaisesRegex(ValueError, 'do not reproduce'):
            paired_row(clip, detector, human)


if __name__ == '__main__':
    unittest.main()
