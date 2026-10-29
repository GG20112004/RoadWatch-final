import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock

import cv2
import numpy as np
from streamlit.testing.v1 import AppTest

from edge.live_zone_check import ZoneOnlyModels,ZONE
from edge.video_zone_check import VideoZoneCheck,VideoZoneWorker,existing_videos,store_upload,validate_input,MAX_BYTES,CAMERA
from shared.scene_events import SceneEventRecorder


class FakeCapture:
    def __init__(self,count=7,actual=7,fps=10):
        self.count,self.actual,self.fps=count,actual,fps
        self.index=0
        self.released=False
    def isOpened(self):return True
    def get(self,key):return self.fps if key==cv2.CAP_PROP_FPS else self.count
    def read(self):
        if self.index>=self.actual:return False,None
        self.index+=1
        return True,np.zeros((90,160,3),dtype=np.uint8)
    def release(self):self.released=True


class VideoZoneTests(unittest.TestCase):
    def test_upload_ignores_untrusted_name_and_checks_size_and_cached_digest(self):
        with tempfile.TemporaryDirectory() as directory:
            content=b'test input, not a real MP4'
            path=store_upload('../../outside.mp4',content,directory)
            self.assertEqual(path.parent,Path(directory).resolve())
            self.assertEqual(path.stem,hashlib.sha256(content).hexdigest())
            self.assertEqual(store_upload('another.mp4',content,directory),path)
            with self.assertRaisesRegex(ValueError,'MP4'):store_upload('x.exe',content,directory)
            with self.assertRaisesRegex(ValueError,'nonempty'):store_upload('x.mp4',b'',directory)
            huge=Mock();huge.__len__=Mock(return_value=MAX_BYTES+1)
            with self.assertRaisesRegex(ValueError,'100 MiB'):store_upload('x.mp4',huge,directory)
            path.write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError,'fingerprint'):store_upload('x.mp4',content,directory)

    def test_source_allowlist_rejects_escape_and_changed_upload(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            video=root/'data/evaluation/walking.mp4';video.parent.mkdir(parents=True);video.write_bytes(b'input')
            (video.parent/'manifest.json').write_text(json.dumps({'clips':[
                {'id':'walking-review','path':'data/evaluation/walking.mp4'},
                {'id':'escape','path':'outside.mp4'}]}))
            outside=root/'outside.mp4';outside.write_bytes(b'outside')
            self.assertEqual(list(existing_videos(root)),['walking-review'])
            self.assertEqual(validate_input(video,root,root/'uploads')[0],video)
            with self.assertRaisesRegex(ValueError,'existing project'):validate_input(outside,root,root/'uploads')
            upload=store_upload('test.mp4',b'input',root/'uploads')
            validate_input(upload,root,root/'uploads')
            upload.write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError,'fingerprint'):validate_input(upload,root,root/'uploads')

    def worker(self,root,capture,models=None):
        path=root/'input.mp4';path.write_bytes(b'generated input fixture')
        models=models or Mock(versions={'objects':'generated fixture'})
        if not models.infer.return_value or not isinstance(models.infer.return_value,tuple):
            models.infer.return_value=(.99,.99,[{'track_id':'one','class_name':'person','kind':'Tracked object','box':[.2,.2,.8,.9]}])
        recorder=SceneEventRecorder(root,root/'storage/incidents.sqlite3',CAMERA,{'objects':'generated fixture'},config={'zone':ZONE},mode='offline video replay')
        return VideoZoneWorker(path,hashlib.sha256(path.read_bytes()).hexdigest(),ZoneOnlyModels(models),recorder,realtime=False,capture_factory=lambda source:capture)

    def test_replay_uses_source_frame_clock_and_retains_alert_after_eof(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);capture=FakeCapture()
            worker=self.worker(root,capture)
            worker.run()
            self.assertTrue(capture.released)
            self.assertEqual(worker.sample_times,[0.,.3,.6])
            self.assertEqual(worker.snapshot()['status'],'Replay complete')
            self.assertEqual(len(worker.snapshot()['alerts']),1)
            self.assertEqual(worker.snapshot()['alerts'][0]['clock'],.3)
            check=VideoZoneCheck(root);check.run_root=root;check.database=root/'storage/incidents.sqlite3'
            check.workers={CAMERA:worker};check.capture_mode='offline video replay'
            event=check.events()[0]
            self.assertEqual(event['end_seconds'],.3)
            self.assertEqual(event['mode'],'offline video replay')
            check.evidence(event)
            self.assertEqual(len(check.alarm_alerts()),1)
            self.assertTrue(check.review(event['event_id'],'Fixture reviewer'))
            report=json.loads(check.save_report().read_text())
            self.assertFalse(report['camera_start_requested'])
            self.assertEqual(report['camera_start_count'],0)
            self.assertFalse(report['video_run']['camera_opened'])
            self.assertFalse(report['sound_heard_self_report'])
            self.assertEqual(report['verified_evidence_count'],1)

    def test_failed_truncated_and_stopped_runs_cannot_claim_complete_video_check(self):
        for capture,stop in [(FakeCapture(count=40,actual=7),False),(FakeCapture(),True),(FakeCapture(fps=float('nan')),False),(FakeCapture(count=4000,fps=10),False)]:
            with self.subTest(capture=capture,stop=stop),tempfile.TemporaryDirectory() as directory:
                root=Path(directory);worker=self.worker(root,capture)
                if stop:worker.stop()
                worker.run()
                self.assertNotEqual(worker.snapshot()['status'],'Replay complete')
                self.assertTrue(capture.released)
                check=VideoZoneCheck(root);check.run_root=root;check.database=root/'storage/incidents.sqlite3'
                check.workers={CAMERA:worker};check.capture_mode='offline video replay'
                with self.assertRaises(ValueError):check.save_report()

    def test_high_accident_and_fight_scores_without_people_raise_no_zone_alert(self):
        with tempfile.TemporaryDirectory() as directory:
            models=Mock(versions={'objects':'fixture'})
            models.infer.return_value=(.99,.99,[])
            worker=self.worker(Path(directory),FakeCapture(),models)
            worker.run()
            self.assertEqual(worker.snapshot()['status'],'Replay complete')
            self.assertFalse(worker.snapshot()['alerts'])
            self.assertEqual(worker.scene_recorder.saved_count,0)

    def test_default_ui_selects_downloaded_walking_clip_and_can_switch_to_webcam(self):
        app=AppTest.from_string('from dashboard.live_zone_panel import render_live_zone_check\nrender_live_zone_check()',default_timeout=20).run()
        self.assertFalse(app.exception)
        self.assertIsInstance(app.session_state['live_zone_check'],VideoZoneCheck)
        self.assertEqual(app.selectbox(key='zone_check_clip').value,'walking-review')
        self.assertEqual(app.button(key='start_zone_check').label,'Start guided video')
        app.radio(key='zone_check_input').set_value('Upload MP4').run()
        self.assertFalse(app.exception)
        self.assertTrue(app.button(key='start_zone_check').disabled)
        self.assertEqual(len(app.get('file_uploader')),1)
        app.radio(key='zone_check_input').set_value('Laptop webcam').run()
        self.assertFalse(app.exception)
        self.assertNotIsInstance(app.session_state['live_zone_check'],VideoZoneCheck)
        self.assertEqual(app.button(key='start_zone_check').label,'Start guided webcam')
        self.assertFalse(app.session_state['live_zone_check'].workers)
