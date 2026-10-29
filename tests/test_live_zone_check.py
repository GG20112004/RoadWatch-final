import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock,patch

from streamlit.testing.v1 import AppTest
from edge.live_zone_check import CameraStartGuard,LiveZoneCheck,ZoneOnlyModels,ZONE,CAMERA
from shared.scene_events import SceneEventRecorder


class LiveZoneCheckTests(unittest.TestCase):
    def test_inactive_page_opens_no_device_and_guard_blocks_conflicting_starts(self):
        with tempfile.TemporaryDirectory() as directory:
            check=LiveZoneCheck(directory)
            factory=Mock()
            main=SimpleNamespace(workers={'camera':SimpleNamespace(thread=SimpleNamespace(is_alive=lambda:True))})
            with self.assertRaisesRegex(ValueError,'Stop the camera'):check.start(main,models_factory=factory)
            factory.assert_not_called()
            self.assertIsNone(check.database)
            check.workers={'test':SimpleNamespace(thread=SimpleNamespace(is_alive=lambda:True))}
            original=Mock()
            guard=CameraStartGuard(original,check)
            with self.assertRaisesRegex(ValueError,'Stop the guided'):guard.start('camera')
            original.start.assert_not_called()
            check.workers={}
            guard.start('camera');original.start.assert_called_once_with('camera')

    def test_only_zone_tracks_are_routed_and_model_scores_do_not_trigger_test_alarm(self):
        base=Mock(versions={'objects':'test'})
        base.infer.return_value=(.95,.95,[{'kind':'Accident region','box':[0,0,1,1]},
                                        {'track_id':'one','class_name':'person','box':[.2,.2,.8,1.]}])
        adapter=ZoneOnlyModels(base)
        accident,fight,boxes=adapter.infer('generated test frame','window',1.)
        self.assertIsNone(accident);self.assertIsNone(fight)
        self.assertEqual(len(boxes),1)
        self.assertEqual(boxes[0]['track_id'],'one')

    def test_isolated_evidence_review_and_self_report_do_not_claim_observed_audio(self):
        with tempfile.TemporaryDirectory() as directory:
            check=LiveZoneCheck(directory)
            with self.assertRaisesRegex(ValueError,'Start a guided'):check.save_report()
            check.run_root=Path(directory)/'run';check.database=check.run_root/'storage/incidents.sqlite3'
            check.capture_mode='injected test capture';check.start_count=1
            with self.assertRaisesRegex(ValueError,'No saved zone'):check.save_report()
            recorder=SceneEventRecorder(check.run_root,check.database,CAMERA,{'objects':'test'},
                config={'zone':ZONE},mode='generated numeric replay')
            event=recorder.save({'kind':'intrusion','track_id':'one','start':0.,'end':.3,
                'object':{'box':[.2,.2,.8,1.]},'reason':'generated test area'},'2026-10-14T00:00:00Z',(320,180))
            self.assertTrue(check.review(event['event_id'],'Test reviewer'))
            self.assertFalse(check.review(event['event_id'],'Duplicate'))
            report=json.loads(check.save_report(False,False,{'enabled':False,'latched':False}).read_text())
            self.assertEqual(report['candidate_count'],1)
            self.assertEqual(report['acknowledged_count'],1)
            self.assertEqual(report['capture_mode'],'injected test capture')
            self.assertFalse(report['sound_heard_self_report'])
            self.assertFalse(report['production_database_modified'])
            path=check.evidence(event);path.write_bytes(path.read_bytes()+b'changed')
            with self.assertRaisesRegex(ValueError,'fingerprint'):check.save_report()

    def test_guided_ui_is_inactive_and_does_not_make_a_pass_claim(self):
        app=AppTest.from_string('from dashboard.live_zone_panel import render_live_zone_check\nrender_live_zone_check()',
                               default_timeout=20).run()
        self.assertFalse(app.exception)
        check=app.session_state['live_zone_check']
        self.assertIsNone(check.models);self.assertIsNone(check.database)
        self.assertFalse(check.workers)
        self.assertTrue(app.button(key='start_zone_check'))
        self.assertTrue(app.button(key='start_zone_check').disabled)
        self.assertFalse(app.success)
        self.assertTrue(any('Camera inactive' in c.value for c in app.caption))

    def test_demo_requires_explicit_opt_in_and_does_not_load_models_on_enable(self):
        app=AppTest.from_string('from dashboard.live_zone_panel import render_live_zone_check\nrender_live_zone_check()',default_timeout=20).run()
        self.assertFalse(app.checkbox(key='zone_demo_enabled').value)
        self.assertTrue(app.button(key='start_zone_check').disabled)
        self.assertTrue(any('NOT a restricted zone' in item.value for item in app.warning))
        app.checkbox(key='zone_demo_enabled').check().run()
        self.assertFalse(app.exception)
        self.assertFalse(app.button(key='start_zone_check').disabled)
        self.assertIsNone(app.session_state['live_zone_check'].models)
        self.assertFalse(app.session_state['live_zone_check'].workers)

    def test_demo_alarm_labels_are_explicit_without_changing_deduplication_ids(self):
        from dashboard.live_zone_panel import demonstration_alerts
        original=[{'id':'fixture:1','camera':'VIDEO-ZONE-CHECK','category':'intrusion candidate','clock':.3}]
        self.assertEqual(demonstration_alerts(original,False),[])
        shown=demonstration_alerts(original,True)[0]
        self.assertEqual(shown['id'],'fixture:1')
        self.assertEqual(shown['clock'],.3)
        self.assertIn('not a detected incident',shown['category'])
        self.assertEqual(original[0]['category'],'intrusion candidate')

    def test_webcam_preview_does_not_label_the_artificial_area_as_restricted(self):
        with tempfile.TemporaryDirectory() as directory,patch('edge.live_zone_check.CameraWorker.start') as start:
            check=LiveZoneCheck(directory)
            check.start(models_factory=lambda:SimpleNamespace(versions={'objects':'fixture'}),capture_factory=Mock())
            worker=next(iter(check.workers.values()))
            self.assertIsNone(worker.scene_config['zone'])
            self.assertEqual(worker.scene_rules.zone,ZONE)
            self.assertEqual(worker.scene_recorder.config['zone'],ZONE)
            start.assert_called_once()
