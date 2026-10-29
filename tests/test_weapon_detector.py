import hashlib
import json
from pathlib import Path
import tempfile
import time
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

import numpy as np
import torch

from edge.road_video_check import RoadVideoCheck, road_profile
from edge.weapon_detector import LABEL, PossibleWeaponDetector, latest_run
from shared.model_status import weapon_status
from shared.street_video_library import street_videos


class FakeYolo:
    """Returns one box on frames where `hit` is true, cycling through the given pattern."""
    def __init__(self, pattern):
        self.pattern, self.n, self.calls = pattern, 0, []
    def predict(self, frame, **kwargs):
        self.calls.append(kwargs)
        hit = self.pattern[self.n % len(self.pattern)]; self.n += 1
        h, w = frame.shape[:2]
        xyxy = torch.tensor([[w * .1, h * .2, w * .3, h * .4]]) if hit else torch.zeros((0, 4))
        conf = torch.tensor([.8]) if hit else torch.zeros((0,))
        return [SimpleNamespace(boxes=SimpleNamespace(xyxy=xyxy, conf=conf))]


def fake_run(root, threshold=.45, tamper=False):
    run = root / '20261021T000000Z'; (run / 'weights').mkdir(parents=True)
    (run / 'weights/best.pt').write_bytes(b'fixture weights')
    digest = hashlib.sha256(b'fixture weights').hexdigest()
    (run / 'report.json').write_text(json.dumps({'checkpoint_sha256': '0' * 64 if tamper else digest,
                                                 'limits': 'fixture limits'}))
    (run / 'threshold-selection.json').write_text(json.dumps({'checkpoint_sha256': digest, 'selected_threshold': threshold,
        'selected': {'tp': 5, 'fp': 1, 'fn': 2, 'precision': 5 / 6, 'recall': 5 / 7, 'f1': .77, 'empty_images_with_any_box': 1},
        'val_images': 10, 'val_empty_images': 4}))
    return run


class PossibleWeaponTests(unittest.TestCase):
    def test_boxes_are_labelled_possible_weapon_and_use_validation_threshold(self):
        with tempfile.TemporaryDirectory() as directory:
            yolo = FakeYolo([True, True, True, False, True])
            detector = PossibleWeaponDetector(fake_run(Path(directory)), model=yolo)
            frame = np.zeros((90, 160, 3), dtype=np.uint8)
            score, boxes = detector.update(frame, 0.)
            self.assertEqual(yolo.calls[0]['conf'], .45)
            self.assertEqual(boxes[0]['kind'], LABEL); self.assertEqual(LABEL, 'possible weapon')
            self.assertAlmostEqual(boxes[0]['box'][0], .1, places=4); self.assertAlmostEqual(score, .8, places=4)
            for t in (.3, .6, .9, 1.2):
                detector.update(frame, t)
            # two consecutive boxed samples start one candidate per episode
            self.assertEqual([c['clock'] for c in detector.candidates], [.3])

    def test_refuses_mismatched_weights(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, 'differ'):
                PossibleWeaponDetector(fake_run(Path(directory), tamper=True), model=FakeYolo([True]))

    def test_road_check_shows_boxes_but_never_alarms(self):
        clip = street_videos()['street-wrong_way-incident']
        with tempfile.TemporaryDirectory() as directory:
            models = Mock(versions={'accident': 'fixture-accident', 'fight': 'fixture-fight'})
            models.infer.return_value = (None, None, [])
            detector = PossibleWeaponDetector(fake_run(Path(directory)), model=FakeYolo([True]))
            check = RoadVideoCheck(Path(directory) / 'runs')
            profile = {**road_profile(clip), 'fall_enabled': False, 'weapon_enabled': True}
            check.start_video(clip['absolute_path'], None, show_camera=False, models_factory=lambda: models, realtime=False,
                              profile=profile, weapon_factory=lambda: detector)
            while check.running():
                time.sleep(.05)
            worker = next(iter(check.workers.values()))
            report = worker.report()
            self.assertEqual(report['status'], 'Replay complete')
            self.assertEqual(report['possible_weapon']['label'], 'possible weapon')
            self.assertEqual(len(report['possible_weapon']['candidates']), 1)
            self.assertEqual(report['confirmations'], []); self.assertEqual(check.alarm_alerts(), [])
            self.assertIn('never alarms', report['coverage']['possible_weapon'])
            self.assertTrue(all(abs(r['possible_weapon'] - .8) < 1e-5 for r in worker.score_rows()))

    def test_option_off_by_default_and_status_reads_saved_files(self):
        self.assertFalse(road_profile({'source_path': 'x.mp4'})['weapon_enabled'])
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); runs = root / 'artifacts/models/weapon'; runs.mkdir(parents=True)
            run = fake_run(runs)
            (run / 'video-check.json').write_text(json.dumps({'videos': [{'video': 'v/t_w003.avi', 'samples': 76,
                'samples_with_box': 9, 'candidates_at': [6.4], 'sheet': 'video-check-t_w003.jpg'}]}))
            status = weapon_status(root)
            self.assertEqual(status['threshold'], .45)
            self.assertIn('6.4s', status['videos'][0]['summary'])
            self.assertEqual(latest_run(runs), run)


if __name__ == '__main__':
    unittest.main()
