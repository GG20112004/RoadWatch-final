import hashlib
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

from streamlit.testing.v1 import AppTest

from edge.anomaly_video_check import AnomalyVideoWorker,AnomalyVideoCheck,CAMERA
from edge.live_zone_check import GuidedChecks,CameraStartGuard
from shared.live_incidents import LiveIncidentRecorder
from shared.review import list_incidents
from test_video_zone_check import FakeCapture


class AnomalyVideoTests(unittest.TestCase):
    def make_worker(self,root,scores,boxes=None,count=None):
        source=root/'input.mp4';source.write_bytes(b'generated fixture, not source video')
        digest=hashlib.sha256(source.read_bytes()).hexdigest()
        models=Mock(versions={'accident':'fixture-accident','fight':'fixture-fight'})
        models.infer.side_effect=[(accident,fight,boxes or []) for accident,fight in scores]
        recorder=LiveIncidentRecorder(root,root/'storage/incidents.sqlite3',CAMERA,models.versions,
            mode='offline video replay',source='fixture.mp4',source_sha256=digest)
        total=(len(scores)-1)*3+1
        capture=FakeCapture(count=count or total,actual=total)
        worker=AnomalyVideoWorker(source,digest,models,recorder,realtime=False,capture_factory=lambda path:capture)
        check=AnomalyVideoCheck(root);check.run_root=root;check.database=recorder.database
        check.workers={CAMERA:worker};check.models=models;check.capture_mode='offline video replay'
        return worker,check

    def test_real_score_pair_routes_to_actual_alarm_and_private_evidence(self):
        with tempfile.TemporaryDirectory() as directory:
            worker,check=self.make_worker(Path(directory),[(.7,None),(.75,None),(.2,.1)],
                boxes=[{'kind':'Accident region','box':[.1,.2,.7,.8]}])
            worker.run()
            self.assertEqual(worker.snapshot()['status'],'Replay complete')
            self.assertEqual(worker.report()['confirmations'][0]['clock'],.3)
            self.assertEqual(worker.report()['confirmations'][0]['category'],'Suspected accident')
            event=check.events()[0]
            self.assertEqual(event['incident_type'],'Suspected accident')
            self.assertEqual((event['start_seconds'],event['end_seconds']),(0.,.3))
            check.evidence(event)
            check.review(event['event_id'],'Automated fixture review')
            report=json.loads(check.save_report().read_text())
            self.assertFalse(report['artificial_zone_enabled'])
            self.assertFalse(report['camera_opened'])
            self.assertFalse(report['sound_heard_self_report'])
            self.assertEqual(report['acknowledged_count'],1)
            self.assertEqual(report['verified_evidence_count'],1)

    def test_people_presence_and_overlapping_boxes_never_trigger_anomaly_alert(self):
        with tempfile.TemporaryDirectory() as directory:
            worker,check=self.make_worker(Path(directory),[(.1,None),(.1,.2),(.1,.2)],
                boxes=[{'kind':'Tracked object','class_name':'person','track_id':'one','score':.99,'box':[.2,.2,.8,1.]},
                       {'kind':'Tracked object','class_name':'car','track_id':'two','score':.99,'box':[.2,.2,.8,1.]}])
            worker.run()
            self.assertFalse(check.alarm_alerts())
            self.assertFalse(check.events())
            self.assertEqual(json.loads(check.save_report().read_text())['saved_candidate_count'],0)

    def test_isolated_high_scores_do_not_bypass_two_sample_policy(self):
        with tempfile.TemporaryDirectory() as directory:
            worker,check=self.make_worker(Path(directory),[(.7,None),(.1,.8),(.7,.8)])
            worker.run()
            self.assertFalse(check.events());self.assertFalse(check.alarm_alerts())

    def test_fight_warmup_and_strict_threshold_then_pair_confirm_at_source_time(self):
        with tempfile.TemporaryDirectory() as directory:
            worker,check=self.make_worker(Path(directory),[(.1,None),(.1,.8),(.1,.81),(.1,.82),(.1,.1)])
            worker.run()
            self.assertEqual(worker.report()['confirmations'][0]['category'],'Suspected fight')
            self.assertAlmostEqual(worker.report()['confirmations'][0]['clock'],.9)
            self.assertEqual(check.events()[0]['incident_type'],'Suspected fight')

    def test_interrupted_or_truncated_run_is_not_a_complete_report(self):
        with tempfile.TemporaryDirectory() as directory:
            worker,check=self.make_worker(Path(directory),[(.1,None),(.1,None)],count=40)
            worker.run()
            self.assertEqual(worker.snapshot()['status'],'Video check failed')
            with self.assertRaisesRegex(ValueError,'interrupted'):check.save_report()

    def test_actual_anomaly_panel_defaults_to_street_fight_without_loading_models(self):
        app=AppTest.from_string('from dashboard.anomaly_video_panel import render_anomaly_video\nrender_anomaly_video()',default_timeout=20).run()
        self.assertFalse(app.exception)
        self.assertEqual(app.selectbox(key='anomaly_video_clip').value,'street-fight-incident')
        self.assertFalse(app.button(key='start_anomaly_video').disabled)
        check=app.session_state['anomaly_video_check']
        self.assertIsNone(check.models);self.assertFalse(check.workers)
        self.assertNotIn('live_zone_check',app.session_state)
        self.assertTrue(any('No artificial zone' in item.value for item in app.info))

    def test_any_running_guided_check_blocks_competing_camera_start(self):
        idle=SimpleNamespace(running=lambda:False);busy=SimpleNamespace(running=lambda:True)
        hub=Mock();guard=CameraStartGuard(hub,GuidedChecks([None,idle,busy]))
        with self.assertRaises(ValueError):guard.start('camera')
        hub.start.assert_not_called()
