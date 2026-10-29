from pathlib import Path
import hashlib
import tempfile
import unittest
from unittest.mock import Mock, patch

from edge.prepare_review_videos import add_review_record, download_asset
from edge.evaluate_videos import evaluate_clip
from shared.incidents import sha256_file


class ReviewVideoTests(unittest.TestCase):
    def test_preparing_again_preserves_manual_labels_and_split_and_rejects_changed_source(self):
        record = {'id': 'review', 'path': 'data/evaluation/review.mp4',
                  'source_group': 'original', 'source_sha256': 'a'*64}
        manifest = {'clips': []}
        add_review_record(manifest, record)
        manifest['clips'][0].update(labels={'accident': False, 'fight': True},
                                    label_basis='Manual review', split='test')
        add_review_record(manifest, record)
        self.assertEqual(len(manifest['clips']), 1)
        self.assertEqual(manifest['clips'][0]['labels'], {'accident': False, 'fight': True})
        self.assertEqual(manifest['clips'][0]['split'], 'test')
        with self.assertRaises(RuntimeError):
            add_review_record(manifest, {**record, 'source_sha256': 'b'*64})

    def test_checksum_failure_and_oversize_do_not_install_file_or_overwrite_changed_copy(self):
        data = b'good'
        asset = {'filename': 'fixture.mp4', 'bytes': len(data),
                 'md5': hashlib.md5(data, usedforsecurity=False).hexdigest()}
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory)/'fixture.mp4'
            for payload in (b'bad!', b'oversized'):
                response = Mock()
                response.__enter__ = Mock(return_value=response)
                response.__exit__ = Mock(return_value=False)
                response.iter_content.return_value = [payload]
                session = Mock()
                session.get.return_value = response
                with self.assertRaises(RuntimeError):
                    download_asset(session, target, asset)
                self.assertFalse(target.exists())
                self.assertFalse(target.with_suffix('.mp4.part').exists())
            target.write_bytes(b'bad!')
            session = Mock()
            with self.assertRaises(RuntimeError):
                download_asset(session, target, asset)
            self.assertEqual(target.read_bytes(), b'bad!')
            session.get.assert_not_called()

    def test_complete_long_demo_can_be_scored_but_over_five_minutes_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root/'clip.mp4'
            path.write_bytes(b'fixture')
            clip = {'path': 'clip.mp4', 'source_sha256': sha256_file(path)}
            for frames, expected in ((1300, 'complete'), (3010, 'failed')):
                capture, models = Mock(), Mock()
                capture.isOpened.return_value = True
                capture.get.side_effect = [10, frames]
                capture.read.side_effect = [(True, object()) for _ in range(frames)]+[(False, None)]
                models.infer.return_value = (.2, .1, [])
                with patch('edge.evaluate_videos.cv2.VideoCapture', return_value=capture):
                    row = evaluate_clip(clip, models, root)
                self.assertEqual(row['status'], expected)
                if expected == 'complete':
                    self.assertEqual(row['duration_seconds'], 130)
                    self.assertIs(row['predictions']['fight'], False)
                else:
                    self.assertIsNone(row['predictions']['fight'])
                    models.infer.assert_not_called()
                capture.release.assert_called_once()
