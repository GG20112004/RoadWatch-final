import unittest
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from shared.source_vehicle_audit import audit_target, box_iou
from shared.incidents import sha256_file


def fixture(wrong_object=False, annotation_end=12000):
    box = [.2,.2,.3,.3]
    samples = [{'time_seconds':float(t), 'objects':[
        {'track_id':'car-1', 'class_name':'car', 'box': [.7,.7,.8,.8] if wrong_object else box}]}
        for t in range(3)]
    frames = [{'timestamp':10000+t*1000,'detections':[{'object_id':'target','boundingbox':box}]} for t in range(3)]
    events = [{'track_id':'car-1','start':0.,'confirmed_at':2.}]
    annotation = {'start_timestamp':'10000','end_timestamp':str(annotation_end)}
    return samples, events, frames, 10000, 'target', annotation


class SourceVehicleAuditTests(unittest.TestCase):
    def test_warning_on_another_vehicle_or_outside_source_time_is_not_credited(self):
        self.assertEqual(audit_target(*fixture())['summary']['target_supported_events'], 1)
        for args in (fixture(wrong_object=True), fixture(annotation_end=11000)):
            self.assertEqual(audit_target(*args)['summary']['target_supported_events'], 0)

    def test_missing_target_and_track_switch_cannot_establish_target_continuity(self):
        args = fixture()
        args[0][0]['objects'][0]['track_id'] = 'earlier-id'
        result = audit_target(*args)
        self.assertFalse(result['events'][0]['target_supported'])
        args = fixture()
        args[2][-1]['detections'] = []
        self.assertFalse(audit_target(*args)['events'][0]['target_supported'])

    def test_wrong_capture_alignment_and_invalid_boxes_are_rejected(self):
        args = fixture()
        args[2][1]['timestamp'] += 100
        with self.assertRaisesRegex(ValueError, 'align'):
            audit_target(*args)
        with self.assertRaises(ValueError):
            box_iou([.4,.2,.3,.3],[.2,.2,.3,.3])
        self.assertEqual(box_iou([0,0,.1,.1],[.9,.9,1,1]),0)

    def test_dashboard_exposes_unsupported_target_and_hides_changed_metadata(self):
        from streamlit.testing.v1 import AppTest
        with TemporaryDirectory() as directory:
            root = Path(directory)
            metadata = root/'data/evaluation/source.json'
            metadata.parent.mkdir(parents=True)
            metadata.write_bytes(b'publisher observations')
            report = root/'report.json'
            report.write_bytes(b'current report')
            names = ('edge/audit_stationary.py','shared/source_vehicle_audit.py')
            for name in names:
                path = root/name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b'current code')
            result = {'source_report_sha256':sha256_file(report), 'source_clip_sha256':'clip-digest',
                      'source_metadata_path':metadata.relative_to(root).as_posix(),
                      'source_metadata_sha256':sha256_file(metadata),
                      'code_sha256':{name:sha256_file(root/name) for name in names},
                      'summary':{'target_matched_samples':11,'source_target_visible_samples':34,
                                 'candidate_events':0,'target_supported_events':0}, 'events':[]}
            output = root/'storage/traffic_diagnostics/ota-stationary-01-object-audit.json'
            output.parent.mkdir(parents=True)
            output.write_text(json.dumps(result))
            with patch('dashboard.traffic_evaluation_panel.ROOT', root), \
                 patch('dashboard.traffic_evaluation_panel.REPORT', report):
                app = AppTest.from_string("from dashboard.traffic_evaluation_panel import render_stationary_source_audit\n"
                      "render_stationary_source_audit({'id':'ota-stationary-01','source_sha256':'clip-digest'})").run()
                self.assertFalse(app.exception)
                self.assertTrue(any('No stationary warning is verified' in w.value for w in app.warning))
                metadata.write_bytes(b'changed publisher observations')
                app.run()
                self.assertFalse(app.exception)
                self.assertFalse(app.warning)
                self.assertTrue(any('Older stationary source audit hidden' in c.value for c in app.caption))
