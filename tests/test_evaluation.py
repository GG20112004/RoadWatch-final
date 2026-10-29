import copy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch, Mock

from shared.evaluation import ClipDecision, metrics, save_manifest, load_manifest, update_labels, manifest_hash
from shared.incidents import sha256_file
from shared.live_incidents import LiveIncidentRecorder
from edge.evaluate_videos import evaluate_clip


class EvaluationTests(unittest.TestCase):
    def test_two_sample_policy_matches_live_groups_across_gaps_and_unknowns(self):
        sequences = [
            [(0, .6), (.3, .6)], [(0, .9), (.3, None), (.6, .9)],
            [(0, .9), (1, .9)], [(0, .9), (.3, .1), (.6, .9)],
            [(0, .81), (.3, .81), (.6, None)], [(0, .8), (.3, .8)],
        ]
        with tempfile.TemporaryDirectory() as directory:
            for kind in ('accident', 'fight'):
                for samples in sequences:
                    with self.subTest(kind=kind, samples=samples):
                        root = Path(directory)
                        recorder = LiveIncidentRecorder(root, root/'test.sqlite3', 'test', {'accident':'test', 'fight':'test'})
                        decision = ClipDecision(kind)
                        with patch.object(recorder, 'save_group', return_value={'event_id':'test'}):
                            for timestamp, score in samples:
                                decision.append(timestamp, score)
                                recorder.record(time_seconds=timestamp, observed_at_utc='2026-10-03T00:00:00Z',
                                    accident_score=score if kind == 'accident' else None,
                                    fight_score=score if kind == 'fight' else None, boxes=[], source_size=(2,2))
                            recorder.flush()
                        self.assertEqual(decision.found, recorder.saved_count > 0)

    def test_insufficient_data_is_not_a_negative_prediction(self):
        decision = ClipDecision('fight')
        for index in range(7):
            decision.append(index*.3, None)
        decision.append(2.1, .1)
        self.assertIsNone(decision.prediction)
        decision.append(2.4, .1)
        self.assertIs(decision.prediction, False)

    def test_invalid_scores_and_duplicate_timestamps_are_rejected(self):
        decision = ClipDecision('accident')
        for bad in (float('nan'), float('inf'), -.1, 1.1):
            with self.assertRaises(ValueError):
                decision.append(0, bad)
        decision.append(0, .5)
        with self.assertRaises(ValueError):
            decision.append(0, .7)

    @staticmethod
    def row(identifier, truth, prediction, status='complete', split='development'):
        return {'id':identifier, 'split':split, 'source_group':identifier, 'status':status,
                'labels':{'accident':truth, 'fight':None}, 'predictions':{'accident':prediction, 'fight':None}}

    def test_confusion_metrics_have_known_values_and_exclude_unknowns_and_failures(self):
        rows = [self.row('tp', True, True), self.row('fn', True, False),
                self.row('tn', False, False), self.row('fp', False, True),
                self.row('unknown-label', None, False), self.row('unknown-prediction', False, None),
                self.row('failed', False, False, status='failed'), self.row('other-split', False, True, split='test')]
        result = metrics(rows, 'accident', 'development')
        self.assertEqual([result[key] for key in ('tp','fp','tn','fn')], [1,1,1,1])
        self.assertEqual(result['evaluated_clips'], 4)
        self.assertEqual(result['excluded_clips'], 3)
        self.assertEqual([result[key] for key in ('accuracy','precision','recall','specificity','f1')], [.5]*5)

    def test_accuracy_is_withheld_for_a_single_class_or_empty_set(self):
        for rows in ([], [self.row('positive', True, True)], [self.row('negative', False, False)]):
            result = metrics(rows, 'accident', 'development')
            for metric in ('accuracy', 'precision', 'f1'):
                self.assertIsNone(result[metric])
        self.assertIsNone(metrics([], 'fight', 'test')['recall'])

    def test_repeated_source_groups_are_not_counted_as_independent_videos(self):
        rows = [self.row('first', True, True), self.row('second', False, False)]
        rows[1]['source_group'] = rows[0]['source_group']
        result = metrics(rows, 'accident', 'development')
        self.assertEqual(result['evaluated_clips'], 2)
        self.assertEqual(result['original_source_groups'], 1)


class ManifestTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        file = self.root/'data/evaluation/clip.mp4'
        file.parent.mkdir(parents=True)
        file.write_bytes(b'fixture bytes')
        self.path = file.parent/'manifest.json'
        self.clip = {'id':'test', 'path':'data/evaluation/clip.mp4', 'source_group':'original',
                     'source_sha256':sha256_file(file), 'split':'development',
                     'labels':{'accident':None, 'fight':None}, 'label_basis':''}
        self.manifest = {'schema_version':1, 'clips':[self.clip]}

    def test_labels_are_unknown_until_review_and_survive_restart(self):
        save_manifest(self.manifest, self.path, self.root)
        before = manifest_hash(load_manifest(self.path, self.root))
        update_labels('test', {'accident':False, 'fight':False}, 'Reviewer', self.path, self.root)
        loaded = load_manifest(self.path, self.root)
        self.assertEqual(loaded['clips'][0]['labels'], {'accident':False, 'fight':False})
        self.assertNotEqual(before, manifest_hash(loaded))

    def test_grouped_video_and_duplicate_hash_split_leakage_is_rejected(self):
        for same_group in (True, False):
            other = {**copy.deepcopy(self.clip), 'id':'other', 'split':'test',
                     'source_group':'original' if same_group else 'different'}
            manifest = {'schema_version':1, 'clips':[self.clip, other]}
            with self.assertRaisesRegex(ValueError, 'cannot cross dataset splits'):
                save_manifest(manifest, self.path, self.root)

    def test_known_labels_need_a_source_and_numeric_labels_are_rejected(self):
        for value in (True, 1, 'true'):
            manifest = copy.deepcopy(self.manifest)
            manifest['clips'][0]['labels']['accident'] = value
            with self.assertRaises(ValueError):
                save_manifest(manifest, self.path, self.root)

    def test_outside_path_and_empty_reviewer_are_rejected_without_writes(self):
        manifest = copy.deepcopy(self.manifest)
        manifest['clips'][0]['path'] = '../outside.mp4'
        with self.assertRaises(ValueError):
            save_manifest(manifest, self.path, self.root)
        self.assertFalse(self.path.exists())
        save_manifest(self.manifest, self.path, self.root)
        before = self.path.read_bytes()
        with self.assertRaises(ValueError):
            update_labels('test', {'accident':False, 'fight':False}, '', self.path, self.root)
        self.assertEqual(before, self.path.read_bytes())

    def test_truncated_video_is_excluded_even_after_positive_samples(self):
        capture = Mock()
        capture.isOpened.return_value = True
        capture.get.side_effect = [10, 20]
        capture.read.side_effect = [(True, object()) for _ in range(8)]+[(False,None)]
        models = Mock()
        models.infer.return_value = (.9,.9,[])
        with patch('edge.evaluate_videos.cv2.VideoCapture',return_value=capture):
            row = evaluate_clip(self.clip,models,self.root)
        self.assertEqual(row['status'],'failed')
        self.assertIsNone(row['predictions']['accident'])
        self.assertIn('expected frames',row['error'])
        capture.release.assert_called_once()

    def test_short_clip_does_not_turn_missing_temporal_scores_into_negatives(self):
        capture = Mock()
        capture.isOpened.return_value = True
        capture.get.side_effect = [10, 20]
        capture.read.side_effect = [(True,object()) for _ in range(20)]+[(False,None)]
        models = Mock()
        models.infer.return_value = (.2,None,[])
        with patch('edge.evaluate_videos.cv2.VideoCapture',return_value=capture):
            row = evaluate_clip(self.clip,models,self.root)
        self.assertEqual(row['status'],'complete')
        self.assertIs(row['predictions']['accident'],False)
        self.assertIsNone(row['predictions']['fight'])
        capture.release.assert_called_once()
