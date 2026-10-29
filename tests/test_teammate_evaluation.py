from pathlib import Path
from unittest.mock import Mock,patch
import unittest

from edge.evaluate_teammate_videos import evaluate_clip
from shared.teammate_evaluation import human_clip_prediction


def sample(time,key='p1',scored=True):
    return {'time_seconds':time,'people':[{'track_id':key,
              'scores':{'normal':.9,'fighting':.05,'fall':.05} if scored else None}]}


class TeammateEvaluationTests(unittest.TestCase):
    def test_missing_different_person_and_gapped_windows_are_not_correct_negatives(self):
        self.assertFalse(human_clip_prediction([sample(0),sample(.3)],[],'fight'))
        for samples in ([sample(0),sample(.3,'p2')],
                        [sample(0),sample(.3,scored=False),sample(.6)],
                        [sample(0),sample(1.)],[]):
            self.assertIsNone(human_clip_prediction(samples,[],'fight'))

    def test_candidate_classes_remain_separate(self):
        candidates = [{'kind':'fall'}]
        self.assertTrue(human_clip_prediction([],candidates,'fall'))
        self.assertIsNone(human_clip_prediction([],candidates,'fight'))
        with self.assertRaises(ValueError):
            human_clip_prediction([],[],'accident')

    def test_truncated_video_cannot_produce_a_quiet_evaluation(self):
        capture = Mock()
        capture.isOpened.return_value = True
        capture.get.side_effect = lambda key:30 if key==5 else 100
        capture.read.return_value = (False,None)
        with patch('edge.evaluate_teammate_videos.sha256_file',return_value='expected'), \
             patch('edge.evaluate_teammate_videos.cv2.VideoCapture',return_value=capture):
            with self.assertRaisesRegex(ValueError,'Incomplete'):
                evaluate_clip({'path':'fixture.mp4','source_sha256':'expected'},Mock())
        capture.release.assert_called_once()
