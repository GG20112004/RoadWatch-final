from copy import deepcopy
from functools import partial
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

import numpy as np
import torch
from ultralytics.engine.results import Boxes

from edge.evaluate_traffic import evaluate_clip
from shared.evaluation import manifest_hash
from shared.incidents import sha256_file
from shared.review import list_incidents
from shared.traffic_evaluation import (load_manifest, save_manifest, update_review,
                                       predictions_for, report_metrics)
from shared.traffic_rules import validate_traffic_config


def fixture(root):
    video = root / 'data/evaluation/fixture.mp4'
    video.parent.mkdir(parents=True, exist_ok=True)
    video.write_bytes(b'fixture source; fake capture used in unit tests')
    return {'schema_version': 1, 'clips': [{'id': 'fixture', 'path': 'data/evaluation/fixture.mp4',
            'source_group': 'original-fixture', 'source_sha256': sha256_file(video), 'split': 'development',
            'config': validate_traffic_config({'fixed_camera': True, 'stalled_enabled': True,
                       'stalled_seconds': 5, 'lane': [0, 0, 1, 1]}), 'config_reviewed': False,
            'labels': dict(stalled=None, wrong_way=None, crowd=None), 'label_basis': ''}]}


class TrafficEvaluationTests(unittest.TestCase):
    def test_drafts_unknown_labels_disabled_and_short_observations_are_excluded(self):
        with TemporaryDirectory() as folder:
            clip = fixture(Path(folder))['clips'][0]
            found = dict(stalled=1, wrong_way=0, crowd=0)
            self.assertEqual(predictions_for(clip, 10, 30, found, 1)[0], dict.fromkeys(found))
            clip['config_reviewed'] = True
            self.assertTrue(predictions_for(clip, 10, 30, found, 1)[0]['stalled'])
            found['stalled'] = 0
            self.assertIsNone(predictions_for(clip, 4, 15, found, 1)[0]['stalled'])
            self.assertFalse(predictions_for(clip, 10, 30, found, 1)[0]['stalled'])
            clip['config']['crowd_enabled'] = True
            self.assertIsNone(predictions_for(clip, 10, 30, found, .5)[0]['crowd'])

    def test_review_requires_source_integrity_and_invalidates_old_metrics(self):
        with TemporaryDirectory() as folder:
            root = Path(folder); path = root / 'data/evaluation/traffic_rules_manifest.json'
            manifest = fixture(root)
            save_manifest(manifest, path, root)
            digest = manifest_hash(manifest)
            labels = dict(stalled=False, wrong_way=None, crowd=None)
            update_review('fixture', manifest['clips'][0]['config'], labels, 'Reviewer', 'Whole clip reviewed; moving lane.', path, root)
            updated = load_manifest(path, root)
            self.assertNotEqual(digest, manifest_hash(updated))
            self.assertTrue(updated['clips'][0]['config_reviewed'])
            (root / manifest['clips'][0]['path']).write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError, 'Source video changed'):
                update_review('fixture', updated['clips'][0]['config'], labels, 'Reviewer', 'Reviewed', path, root)

    def test_split_and_label_guards(self):
        with TemporaryDirectory() as folder:
            root = Path(folder); path = root / 'data/evaluation/traffic_rules_manifest.json'
            original = fixture(root)
            changed = deepcopy(original); changed['clips'][0]['labels']['stalled'] = False
            with self.assertRaisesRegex(ValueError, 'Known labels'):
                save_manifest(changed, path, root)
            changed = deepcopy(original); duplicate = deepcopy(changed['clips'][0]); duplicate.update(id='duplicate', split='test')
            changed['clips'].append(duplicate)
            with self.assertRaisesRegex(ValueError, 'cannot cross'):
                save_manifest(changed, path, root)
            changed = deepcopy(original); changed['clips'][0]['path'] = '../../outside.mp4'
            with self.assertRaisesRegex(ValueError, 'inside data/evaluation'):
                save_manifest(changed, path, root)

    def test_failed_unknown_and_insufficient_rows_do_not_become_correct_negatives(self):
        def row(identifier, label, prediction, status='complete'):
            return {'id': identifier, 'split': 'development', 'source_group': identifier,
                    'status': status, 'labels': dict(stalled=label, wrong_way=None, crowd=None),
                    'predictions': dict(stalled=prediction, wrong_way=None, crowd=None)}
        rows = [row('positive', True, True), row('negative', False, False),
                row('unknown', None, False), row('insufficient', True, None), row('failed', False, False, 'failed')]
        result = report_metrics(rows)['development']['stalled']
        self.assertEqual((result['tp'], result['tn'], result['excluded_clips']), (1, 1, 3))
        self.assertEqual(result['accuracy'], 1)
        self.assertIsNone(report_metrics(rows)['development']['crowd']['accuracy'])

    def test_replay_uses_video_clock_and_isolated_evidence_and_alert_inputs(self):
        with TemporaryDirectory() as folder:
            root = Path(folder); clip = fixture(root)['clips'][0]; clip['config_reviewed'] = True
            cap = Mock(); cap.isOpened.return_value = True
            cap.get.side_effect = lambda key: 10 if key == 5 else 62
            image = np.zeros((80, 80, 3), dtype=np.uint8)
            cap.read.side_effect = [(True, image)] * 62 + [(False, None)]
            model = Mock()
            boxes = Boxes(torch.tensor([[20., 30., 40., 60., .9, 2.]]), (80, 80))
            model.predict.return_value = [Mock(boxes=boxes)]
            with patch('edge.evaluate_traffic.ROOT', root), patch('edge.evaluate_traffic.cv2.VideoCapture', return_value=cap):
                result = evaluate_clip(clip, model, 'cpu', root / 'separate-check')
            self.assertEqual(result['candidate_counts']['stalled'], 1)
            self.assertEqual(result['alarm_messages'], 1)
            self.assertTrue(result['predictions']['stalled'])
            self.assertEqual(result['sampled_frames'], 21)
            events = list_incidents(root / 'separate-check/storage/incidents.sqlite3')
            self.assertEqual(events[0]['mode'], 'offline video replay')
            self.assertIn('Relative source video time', events[0]['time_meaning'])
            self.assertFalse((root / 'storage/incidents.sqlite3').exists())
            cap.release.assert_called_once()
            for call in model.predict.call_args_list:
                self.assertFalse(call.kwargs['save'])
                self.assertFalse(call.kwargs['show'])

    def test_truncated_decoding_cannot_score_a_quiet_video_as_negative(self):
        with TemporaryDirectory() as folder:
            root = Path(folder); clip = fixture(root)['clips'][0]
            cap = Mock(); cap.isOpened.return_value = True
            cap.get.side_effect = lambda key: 10 if key == 5 else 100
            cap.read.return_value = (False, None)
            with patch('edge.evaluate_traffic.ROOT', root), patch('edge.evaluate_traffic.cv2.VideoCapture', return_value=cap):
                with self.assertRaisesRegex(ValueError, 'Incomplete decoding'):
                    evaluate_clip(clip, Mock(), 'cpu', root / 'separate-check')
            cap.release.assert_called_once()

    def test_dashboard_review_validation_preview_and_stale_report(self):
        from streamlit.testing.v1 import AppTest
        with TemporaryDirectory() as folder:
            root = Path(folder); path = root / 'data/evaluation/traffic_rules_manifest.json'
            report_path = root / 'report.json'; save_manifest(fixture(root), path, root)
            with patch('dashboard.traffic_evaluation_panel.load_manifest', side_effect=lambda: load_manifest(path, root)), \
                 patch('dashboard.traffic_evaluation_panel.update_review', side_effect=partial(update_review, path=path, root=root)), \
                 patch('dashboard.traffic_evaluation_panel.REPORT', report_path):
                app = AppTest.from_string('from dashboard.traffic_evaluation_panel import render_traffic_evaluation\nrender_traffic_evaluation()', default_timeout=10).run()
                self.assertFalse(app.exception)
                next(b for b in app.button if b.label == 'Preview evaluation areas').click().run()
                self.assertFalse(load_manifest(path, root)['clips'][0]['config_reviewed'])
                next(b for b in app.button if b.label == 'Save highway / crowd review').click().run()
                self.assertTrue(any('Watch the entire video' in e.value for e in app.error))
                next(c for c in app.checkbox if c.label == 'I watched the entire video and checked the selected areas and direction').check()
                next(t for t in app.text_input if t.label == 'Highway / crowd label reviewer').set_value('Reviewer')
                next(t for t in app.text_area).set_value('Moving lane reviewed; crowd label remains unknown.')
                next(s for s in app.selectbox if s.label.startswith('Stationary vehicle')).select('No such behaviour in the selected area')
                next(b for b in app.button if b.label == 'Save highway / crowd review').click().run()
                self.assertFalse(app.exception)
                self.assertFalse(load_manifest(path, root)['clips'][0]['labels']['stalled'])
                report_path.write_text(json.dumps({'manifest_sha256': 'stale'}))
                with patch('dashboard.traffic_evaluation_panel.report_is_current', return_value=False):
                    app.run()
                self.assertTrue(any('old results are hidden' in w.value for w in app.warning))


if __name__ == '__main__':
    unittest.main()
