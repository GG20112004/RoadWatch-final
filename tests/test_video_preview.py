import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from shared.incidents import sha256_file
from shared.video_preview import browser_video_path, preview_paths


class VideoPreviewTests(unittest.TestCase):
    def fixture(self, root):
        source = root/'data/evaluation/source.mp4'
        source.parent.mkdir(parents=True)
        source.write_bytes(b'Original labelled inference input')
        return source, {'path':source.relative_to(root).as_posix(), 'source_sha256':sha256_file(source)}

    def test_original_fallback_and_invalid_source_locations(self):
        with TemporaryDirectory() as folder:
            root = Path(folder); source, clip = self.fixture(root)
            self.assertEqual(browser_video_path(clip, root), source)
            with self.assertRaisesRegex(ValueError, 'outside'):
                browser_video_path({**clip, 'path':'../../outside.mp4'}, root)
            with self.assertRaisesRegex(ValueError, 'fingerprint'):
                preview_paths({**clip, 'source_sha256':'../outside'}, root)

    def test_preview_cannot_be_used_after_source_or_preview_changes(self):
        with TemporaryDirectory() as folder:
            root = Path(folder); source, clip = self.fixture(root)
            original = source.read_bytes()
            preview, receipt = preview_paths(clip, root)
            preview.parent.mkdir(parents=True)
            preview.write_bytes(b'Browser copy')
            receipt.write_text(json.dumps({'schema_version':1, 'codec':'H264/yuv420p',
                'source_sha256':clip['source_sha256'], 'preview_sha256':sha256_file(preview)}))
            self.assertEqual(browser_video_path(clip, root), preview)
            self.assertEqual(source.read_bytes(), original)
            preview.write_bytes(b'Changed browser copy')
            with self.assertRaisesRegex(ValueError, 'missing or changed'):
                browser_video_path(clip, root)
            preview.write_bytes(b'Browser copy')
            source.write_bytes(b'Changed source')
            with self.assertRaisesRegex(ValueError, 'missing or changed'):
                browser_video_path(clip, root)
