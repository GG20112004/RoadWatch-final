import io
import json
from pathlib import Path
import tarfile
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

import numpy as np
import torch
from ultralytics.engine.results import Boxes

from edge.evaluate_traffic import evaluate_clip
from edge.prepare_traffic_positives import BoundedSource, tar_headers, draft_example_config
from shared.incidents import sha256_file
from shared.traffic_evaluation import source_timestamps
from shared.traffic_rules import TrafficRules, validate_traffic_config


def fixture(root):
    video = root/'data/evaluation/fixture.mp4'
    video.parent.mkdir(parents=True, exist_ok=True)
    video.write_bytes(b'Fake capture source')
    return {'clips': [{'id': 'fixture', 'path': video.relative_to(root).as_posix(),
            'source_group': 'fixture', 'source_sha256': sha256_file(video), 'split': 'development',
            'config': validate_traffic_config({'fixed_camera': True, 'stalled_enabled': True,
                                               'stalled_seconds': 5, 'lane': [0, 0, 1, 1]}),
            'config_reviewed': False, 'labels': dict(stalled=None, wrong_way=None, crowd=None)}]}


def clock_for(root, clip, times):
    path = root/'data/evaluation/clock.json'
    path.write_text(json.dumps({'schema_version': 1, 'relative_seconds': times,
                    'source_timestamps_ms': [1729700000000+round(time*1000) for time in times]}))
    clip.update(source_clock_path=path.relative_to(root).as_posix(), source_clock_sha256=sha256_file(path))
    return path


class TrafficPositiveTests(unittest.TestCase):
    def test_roundabout_direction_does_not_turn_normal_circulation_into_success(self):
        # Numeric bottom points from the pinned OTA clip, using our existing
        # YOLO/ByteTrack output. No pixels, publisher boxes or labels are fed in.
        trajectory = [(15.325, .4287, .3626), (15.625, .4775, .3694),
            (15.925, .5311, .3745), (16.228, .5864, .3777),
            (16.527, .6358, .3819), (16.830, .6898, .3826),
            (17.128, .7335, .3838), (17.429, .7807, .3844),
            (17.729, .8228, .3872), (18.028, .8578, .3900),
            (18.330, .8918, .3949), (18.631, .9250, .3978)]
        cfg = draft_example_config({'label': 23})
        self.assertEqual(cfg['wrong_way_distance'], .06)
        self.assertEqual(cfg['direction'], 'Right')
        def replay(config, expected_direction=False):
            rules, events = TrafficRules(config), []
            for timestamp, x, y in trajectory:
                x = 1-x if expected_direction else x
                vehicle = {'track_id': '1:19', 'class_name': 'car', 'score': .9,
                           'box': [x-.04, y-.08, x+.04, y]}
                found, _ = rules.update(timestamp, [vehicle], (320, 180))
                events.extend(found)
            return events
        self.assertEqual(replay(cfg), [])
        self.assertEqual(len(replay({**cfg, 'direction':'Left'})), 1)
        events = replay(cfg, expected_direction=True)
        self.assertEqual([event['kind'] for event in events], ['wrong_way'])
        self.assertEqual(events[0]['track_id'], '1:19')
        self.assertAlmostEqual(events[0]['end'], 16.527)
        self.assertGreaterEqual(events[0]['end']-events[0]['start'], 1.)
        self.assertGreaterEqual(events[0]['sample_count'], 4)
        self.assertEqual(draft_example_config({'label':22})['direction'], 'Right')
        self.assertTrue(draft_example_config({'label':22})['wrong_way_enabled'])

    def test_original_capture_clock_controls_confirmation_instead_of_preview_fps(self):
        with TemporaryDirectory() as folder:
            root = Path(folder); clip = fixture(root)['clips'][0]; clip['config_reviewed'] = True
            clock_for(root, clip, [i/20 for i in range(63)])
            cap = Mock(); cap.isOpened.return_value = True
            cap.get.side_effect = lambda key: 10 if key == 5 else 63
            image = np.zeros((100, 100, 3), np.uint8)
            cap.read.side_effect = [(True, image)]*63+[(False, None)]
            boxes = Boxes(torch.tensor([[40., 40., 60., 60., .9, 2.]]), (100, 100))
            model = Mock(); model.predict.return_value = [Mock(boxes=boxes)]
            with patch('edge.evaluate_traffic.ROOT', root), patch('edge.evaluate_traffic.cv2.VideoCapture', return_value=cap):
                result = evaluate_clip(clip, model, 'cpu', root/'check')
            # Preview FPS would suggest 6s and falsely confirm a 5s stationary timer.
            self.assertEqual(result['last_sample_seconds'], 3.)
            self.assertEqual(result['candidate_counts']['stalled'], 0)
            self.assertIsNone(result['predictions']['stalled'])
            self.assertEqual(result['time_basis'], 'Original source capture timestamps')
            cap.release.assert_called_once()

    def test_clock_hash_order_count_and_original_milliseconds_are_checked(self):
        with TemporaryDirectory() as folder:
            root = Path(folder); clip = fixture(root)['clips'][0]
            path = clock_for(root, clip, [0, .1, .2, .3])
            self.assertEqual(source_timestamps(clip, root, 4), [0, .1, .2, .3])
            with self.assertRaisesRegex(ValueError, 'match every'):
                source_timestamps(clip, root, 5)
            path.write_text('changed')
            with self.assertRaisesRegex(ValueError, 'fingerprint'):
                source_timestamps(clip, root)
            for times in ([0, .1, .1, .2], [0, .1, .9, 1.], [0, .1, float('nan'), .3]):
                clock_for(root, clip, times if all(np.isfinite(t) for t in times) else [0, .1, .2, .3])
                if any(not np.isfinite(t) for t in times):
                    content = json.loads(path.read_text()); content['relative_seconds'] = times
                    path.write_text(json.dumps(content)); clip['source_clock_sha256'] = sha256_file(path)
                with self.assertRaisesRegex(ValueError, 'finite, continuous'):
                    source_timestamps(clip, root)
            clock_for(root, clip, [0, .1, .2, .3])
            content = json.loads(path.read_text()); content['source_timestamps_ms'][2] += 1
            path.write_text(json.dumps(content)); clip['source_clock_sha256'] = sha256_file(path)
            with self.assertRaisesRegex(ValueError, 'consistent'):
                source_timestamps(clip, root)

    def test_bad_clock_releases_capture_before_model_inference(self):
        with TemporaryDirectory() as folder:
            root = Path(folder); clip = fixture(root)['clips'][0]
            clock_for(root, clip, [0, .1, .2, .3])
            cap = Mock(); cap.isOpened.return_value = True
            cap.get.side_effect = lambda key: 10 if key == 5 else 63
            model = Mock()
            with patch('edge.evaluate_traffic.ROOT', root), patch('edge.evaluate_traffic.cv2.VideoCapture', return_value=cap):
                with self.assertRaisesRegex(ValueError, 'match every'):
                    evaluate_clip(clip, model, 'cpu', root/'check')
            cap.release.assert_called_once(); model.predict.assert_not_called()

    def test_tar_headers_require_checksum_safe_frame_names_and_aligned_offsets(self):
        stream = io.BytesIO()
        with tarfile.open(fileobj=stream, mode='w', format=tarfile.USTAR_FORMAT) as archive:
            for name in ('frame_1729700000000_000000.jpg', '../outside.jpg', 'frame_1729700000100_000001.jpg'):
                info = tarfile.TarInfo(name); info.size = 100
                archive.addfile(info, io.BytesIO(b'x'*100))
        data = stream.getvalue()
        entries = tar_headers(data)
        self.assertEqual([entry['timestamp_ms'] for entry in entries], [1729700000000, 1729700000100])
        damaged = bytearray(data); damaged[120] ^= 1
        self.assertEqual(len(tar_headers(damaged)), 1)
        self.assertEqual(tar_headers(data[2048:], 2048)[0]['offset'], 2048)

    def test_unhonored_or_truncated_range_cannot_download_a_full_shard(self):
        source = BoundedSource(budget=1000)
        response = Mock(); response.__enter__ = Mock(return_value=response); response.__exit__ = Mock(return_value=False)
        response.status = 200; response.headers = {}
        with patch('edge.prepare_traffic_positives.urllib.request.urlopen', return_value=response):
            with self.assertRaisesRegex(ValueError, 'honor'):
                source.get('https://example.invalid/shard', 0, 99)
        response.read.assert_not_called()
        response.status = 206; response.headers = {'Content-Range': 'bytes 0-99/1000000000'}
        response.read.return_value = b'x'*99
        with patch('edge.prepare_traffic_positives.urllib.request.urlopen', return_value=response):
            with self.assertRaisesRegex(ValueError, 'truncated'):
                source.get('https://example.invalid/shard', 0, 99)
        with self.assertRaisesRegex(ValueError, 'budget'):
            BoundedSource(budget=50).get('https://example.invalid/shard', 0, 99)


if __name__ == '__main__':
    unittest.main()
