import unittest
from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from PIL import Image

from edge.prepare_detrac import write_json
from edge.prepare_detrac_holdout import recover_completed_image

from shared.detrac_holdout import TEST_SEQUENCES, select_frame_roles, validate_holdout_manifest, TrackContinuity


class HoldoutTests(unittest.TestCase):
    def test_completed_cache_recovery_rejects_partial_or_wrong_format(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / 'img00001.jpg'
            path.with_suffix('.jpg.part').write_bytes(b'partial')
            self.assertIsNone(recover_completed_image('source/img00001.jpg', path))
            Image.new('RGB', (960, 540)).save(path, format='JPEG')
            receipt = recover_completed_image('source/img00001.jpg', path)
            self.assertTrue(receipt['recovered_completed_cache'])
            self.assertEqual(receipt['size_bytes'], path.stat().st_size)
            self.assertNotIn('downloaded_at_utc', receipt)
            Image.new('RGB', (50, 50)).save(path, format='JPEG')
            with self.assertRaises(ValueError):
                recover_completed_image('source/img00001.jpg', path)

    def test_receipt_retry_preserves_previous_complete_json(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / 'receipt.json'
            path.write_text('{"old": true}', encoding='utf-8')
            original = Path.replace
            calls = []
            def replacement(source, destination):
                calls.append(1)
                if len(calls) < 3:
                    self.assertEqual(json.loads(path.read_text()), {'old': True})
                    raise PermissionError('Transient Windows file lock')
                return original(source, destination)
            with patch.object(Path, 'replace', replacement), patch('edge.prepare_detrac.time.sleep'):
                write_json(path, {'new': True})
            self.assertEqual(len(calls), 3)
            self.assertEqual(json.loads(path.read_text()), {'new': True})

    def test_frame_selection_preserves_whole_sequence_roles_and_fixed_tracking_cadence(self):
        parameters = {'detection_frames_per_sequence': 2, 'tracking_frames_per_sequence': 3, 'tracking_source_frame_stride': 2}
        rows = select_frame_roles(range(1, 11), parameters)
        self.assertEqual([n for n, roles in rows.items() if roles['detection']], [1, 10])
        self.assertEqual([n for n, roles in rows.items() if roles['tracking']], [3, 5, 7])
        with self.assertRaises(ValueError):
            select_frame_roles([1, 2, 3], parameters)

    def test_split_bytes_and_duplicate_frame_guards(self):
        parameters = {'detection_frames_per_sequence': 2, 'tracking_frames_per_sequence': 3, 'tracking_source_frame_stride': 2}
        frames = [{'sequence': seq, 'frame': n, 'sha256': f'{seq}-{n}', 'original_split': 'UA-DETRAC-test', **roles}
                  for seq in TEST_SEQUENCES for n, roles in select_frame_roles(range(1, 11), parameters).items()]
        manifest = {'original_split': 'UA-DETRAC-test', 'sequences': TEST_SEQUENCES, 'frames': frames}
        development = {'sequences': {'MVI_20011': 'train'}, 'frames': [{'sha256': 'train-bytes'}]}
        self.assertEqual(len(validate_holdout_manifest(manifest, development, parameters)), 8)
        for change in ('recording', 'bytes', 'duplicate', 'missing'):
            sample, dev = deepcopy(manifest), deepcopy(development)
            if change == 'recording':
                dev['sequences'][next(iter(TEST_SEQUENCES))] = 'val'
            elif change == 'bytes':
                dev['frames'][0]['sha256'] = frames[0]['sha256']
            elif change == 'duplicate':
                sample['frames'].append(sample['frames'][0])
            else:
                sample['frames'].pop()
            with self.assertRaises(ValueError, msg=change):
                validate_holdout_manifest(sample, dev, parameters)

    def test_matched_id_changes_are_counted_only_on_adjacent_matches(self):
        counter = TrackContinuity()
        counter.update(1, [7], {7: '1:1'})
        counter.update(9, [7], {7: '1:1'})
        counter.update(17, [7], {7: '1:2'})
        counter.update(25, [7], {})
        counter.update(33, [7], {7: '1:3'})
        result = counter.summary()
        self.assertEqual((result['adjacent_matched_pairs'], result['same_id_pairs'], result['adjacent_id_changes']), (2, 1, 1))
        self.assertEqual(result['visible_missing_returns'], 1)
        self.assertEqual(result['adjacent_pair_stability'], .5)

    def test_absence_or_gap_does_not_create_false_continuity(self):
        counter = TrackContinuity()
        counter.update(1, [7], {7: '1:1'})
        counter.update(9, [], {})
        counter.update(17, [7], {7: '1:2'})
        counter.update(49, [7], {7: '2:1'})
        self.assertEqual(counter.summary()['adjacent_matched_pairs'], 0)
        self.assertEqual(counter.summary()['visible_missing_returns'], 0)
        with self.assertRaises(ValueError):
            counter.update(49, [7], {7: '2:1'})
        with self.assertRaises(ValueError):
            TrackContinuity().update(1, [], {7: '1:1'})


if __name__ == '__main__':
    unittest.main()
