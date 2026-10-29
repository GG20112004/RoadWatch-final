from copy import deepcopy
from pathlib import Path
import tempfile
import unittest

from shared.incidents import sha256_file
from shared.training_data import inspect_manifest, wts_group


class TrainingDataTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        folder = self.root / 'data/training/videos'
        folder.mkdir(parents=True)
        self.manifest = {'schema_version': 1, 'classes': ['accident', 'fight'], 'windows': []}
        for split in ('train', 'val'):
            for index in range(4):
                identifier = f'{split}-{index}'
                file = folder / f'{identifier}.mp4'
                file.write_bytes(identifier.encode())
                self.manifest['windows'].append({'id': identifier, 'split': split, 'source_group': identifier,
                    'path': file.relative_to(self.root).as_posix(), 'source_sha256': sha256_file(file),
                    'start_seconds': 0., 'end_seconds': 2.5,
                    'labels': {'accident': index < 2, 'fight': index >= 2},
                    'reviewer': 'Test reviewer', 'label_basis': 'Fixture labels; not real video ground truth'})

    def check(self, manifest=None):
        return inspect_manifest(manifest or self.manifest, self.root)

    def test_ready_and_counts(self):
        result = self.check()
        self.assertTrue(result['ready'], result['issues'])
        self.assertEqual(result['counts']['val']['fight']['positive_groups'], 2)

    def test_unknown_labels_do_not_become_negatives(self):
        for row in self.manifest['windows']:
            row['labels']['fight'] = None
        result = self.check()
        self.assertFalse(result['ready'])
        self.assertEqual(result['counts']['train']['fight']['negative_windows'], 0)

    def test_source_group_leakage(self):
        self.manifest['windows'][4]['source_group'] = self.manifest['windows'][0]['source_group']
        self.assertTrue(any('Original recording crosses' in i for i in self.check()['issues']))

    def test_duplicate_bytes_leakage_even_with_different_groups(self):
        left, right = self.manifest['windows'][0], self.manifest['windows'][4]
        (self.root / right['path']).write_bytes((self.root / left['path']).read_bytes())
        right['source_sha256'] = left['source_sha256']
        self.assertTrue(any('Identical video crosses' in i for i in self.check()['issues']))

    def test_duplicate_windows_do_not_supply_independent_groups(self):
        self.manifest['windows'][1]['source_group'] = self.manifest['windows'][0]['source_group']
        self.assertFalse(self.check()['ready'])

    def test_hash_changed_and_missing_file(self):
        (self.root / self.manifest['windows'][0]['path']).write_bytes(b'changed')
        (self.root / self.manifest['windows'][1]['path']).unlink()
        issues = self.check()['issues']
        self.assertTrue(any('bytes do not match' in i for i in issues))
        self.assertTrue(any('not downloaded' in i for i in issues))

    def test_required_review_and_interval_and_strict_labels(self):
        invalid = deepcopy(self.manifest)
        invalid['windows'][0].update(reviewer='', end_seconds=float('nan'))
        invalid['windows'][1]['labels']['accident'] = 1
        result = self.check(invalid)
        self.assertFalse(result['ready'])
        self.assertTrue(any('start/end' in i for i in result['issues']))
        self.assertTrue(any('reviewer' in i for i in result['issues']))
        self.assertTrue(any('true, false or null' in i for i in result['issues']))

    def test_video_path_cannot_escape_training_root(self):
        self.manifest['windows'][0]['path'] = '../../outside.mp4'
        self.assertTrue(any('inside data/training/videos' in i for i in self.check()['issues']))

    def test_wts_multi_view_and_normal_trim_groups(self):
        a = 'videos/train/scenario/overhead_view/a.mp4'
        b = 'videos/val/scenario/vehicle_view/b.mp4'
        self.assertEqual(wts_group(a), wts_group(b))
        a = 'videos/train/normal_trimmed/20231013_101813_normal_camera1_event_1/overhead_view/a.mp4'
        b = 'videos/val/normal_trimmed/20231013_101813_normal_camera2_event_2/overhead_view/b.mp4'
        self.assertEqual(wts_group(a), wts_group(b))
        self.manifest['windows'][0]['wts_relative_path'] = a
        self.assertTrue(any('derived original-recording' in i for i in self.check()['issues']))


if __name__ == '__main__':
    unittest.main()
