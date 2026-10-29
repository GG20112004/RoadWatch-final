import hashlib
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest

from streamlit.testing.v1 import AppTest

from edge.road_video_check import ROOT,RoadVideoWorker,current_verdict,detection_input,road_profile
from edge.video_zone_check import VideoZoneWorker
from shared.street_video_library import street_videos
from test_video_zone_check import FakeCapture


class RecordingWorker(VideoZoneWorker):
    def process_sample(self,frame,window,rules,gate,timestamp,observed):return [],[]


class RoadVideoCheckTests(unittest.TestCase):
    def test_verdict_never_claims_safety_and_reports_each_state(self):
        self.assertEqual(current_verdict('Video check failed',[{}],[{}]),'Analysis failed — no reliable verdict')
        self.assertIn('needs review',current_verdict('Running',[{}],[{'id':1}]))
        self.assertIn('misses remain possible',current_verdict('Replay complete',[{}],[]))
        self.assertIn('incomplete',current_verdict('Stopped before completion',[],[]))
        self.assertEqual(current_verdict('Running',[],[]),'Waiting for detection samples')
        self.assertIn('so far',current_verdict('Running',[{}],[]))

    def test_unknown_clip_gets_no_direction_lane_or_restriction(self):
        profile=road_profile({'source_path':'data/road_demo/clips/unknown.mp4'})
        self.assertFalse(profile['traffic']['wrong_way_enabled'])
        self.assertFalse(profile['traffic']['stalled_enabled'])
        self.assertTrue(profile['traffic']['crowd_enabled'])
        self.assertIsNone(profile['zone']);self.assertIsNone(profile['source_clock'])

    def test_plain_clock_is_frame_index_over_fps(self):
        worker=SimpleNamespace(profile={'source_clock':None})
        self.assertAlmostEqual(RoadVideoWorker.source_timestamp(worker,90,30.),3.)

    def test_reviewed_ota_clip_maps_30fps_viewing_frames_to_original_capture_clock(self):
        manifest=json.loads((ROOT/'data/evaluation/traffic_rules_manifest.json').read_text())
        row=next(r for r in manifest['clips'] if r['id']=='ota-roundabout-wrong-way-01')
        profile=road_profile({'source_path':row['path']})
        clock=profile['source_clock'];times=clock['timestamps']
        self.assertTrue(profile['traffic']['wrong_way_enabled'])
        self.assertEqual(times[0],0.)
        worker=SimpleNamespace(profile=profile)
        # Every third 30fps viewing frame is one original frame; ends land on the sidecar span.
        for index in (0,30,len(times)-1):
            self.assertAlmostEqual(RoadVideoWorker.source_timestamp(worker,index*3,30.),times[index],places=6)
        self.assertAlmostEqual(RoadVideoWorker.source_timestamp(worker,(len(times)-1)*3+30,30.),times[-1],places=6)
        between=RoadVideoWorker.source_timestamp(worker,31*3+1,30.)
        self.assertTrue(times[31]<between<times[32])

    def test_results_panel_renders_before_first_sample(self):
        # Regression: an empty score list used to raise KeyError in the rule-index chart.
        app=AppTest.from_string('''
from pathlib import Path
from types import SimpleNamespace
from dashboard.road_video_panel import road_results
worker=SimpleNamespace(digest='a'*64,score_rows=lambda:[],
    snapshot=lambda:{'status':'Running','preview':None,'video_seconds':0.,'sampled_frames':0,'record_error':None,'coverage':{}},
    report=lambda:{'confirmations':[]},confirmations=[])
check=SimpleNamespace(running=lambda:True,alarm_alerts=lambda:[],workers={'road':worker},events=lambda:[])
from edge.road_video_check import ROOT
road_results(check,{'sha256':'a'*64,'duration_seconds':10.,'absolute_path':ROOT/'data/evaluation/ota-wrong-way-01.mp4'})
''',default_timeout=20).run()
        self.assertFalse(app.exception)
        self.assertTrue(any('Waiting for detection samples' in item.value for item in app.info))

    def test_library_clip_detects_on_verified_original_source_interval(self):
        clip=street_videos()['street-wrong_way-incident']
        profile=road_profile(clip)
        self.assertEqual(profile['detection_source'],{'path':clip['source_path'],'sha256':clip['source_sha256'],
                                                      'interval':[float(v) for v in clip['source_interval_seconds']]})
        path,digest,segment,basis=detection_input(clip['absolute_path'],clip['sha256'],profile)
        self.assertEqual(path,(ROOT/clip['source_path']).resolve())
        self.assertEqual(digest,clip['source_sha256'])
        self.assertEqual(segment,tuple(profile['detection_source']['interval']))
        self.assertIn('Original source',basis)
        self.assertNotIn('detection_source',road_profile({'source_path':'data/road_demo/clips/unknown.mp4'}))

    def test_original_source_is_verified_and_confined(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);(root/'data').mkdir()
            original=root/'data/source.mp4';original.write_bytes(b'original fixture')
            viewing=root/'viewing.mp4';viewing.write_bytes(b'viewing fixture')
            good=hashlib.sha256(b'original fixture').hexdigest()
            profile={'detection_source':{'path':'data/source.mp4','sha256':good,'interval':[1.,3.]}}
            self.assertEqual(detection_input(viewing,'v',profile,root)[:3],(original.resolve(),good,(1.,3.)))
            profile['detection_source']['sha256']='0'*64
            with self.assertRaisesRegex(ValueError,'fingerprint'):detection_input(viewing,'v',profile,root)
            profile['detection_source']['path']='../outside.mp4'
            with self.assertRaisesRegex(ValueError,'escaped'):detection_input(viewing,'v',profile,root)
            profile['detection_source']['path']='data/missing.mp4'
            path,digest,segment,basis=detection_input(viewing,'v',profile,root)
            self.assertEqual((path,digest,segment),(viewing,'v',None))
            self.assertIn('missing',basis)

    def test_segment_replay_reads_only_the_interval_with_excerpt_relative_clock(self):
        with tempfile.TemporaryDirectory() as directory:
            source=Path(directory)/'source.mp4';source.write_bytes(b'fixture')
            digest=hashlib.sha256(b'fixture').hexdigest()
            worker=RecordingWorker(source,digest,None,None,realtime=False,capture_factory=lambda path:FakeCapture(count=40,actual=40,fps=10))
            worker.segment=(1.,2.5)
            worker.run()
            self.assertEqual(worker.snapshot()['status'],'Replay complete')
            self.assertEqual([round(t,2) for t in worker.sample_times],[0.,.3,.6,.9,1.2])
            report=worker.report()
            self.assertEqual(report['expected_frames'],15)
            self.assertEqual(report['source_segment_seconds'],[1.,2.5])
            outside=RecordingWorker(source,digest,None,None,realtime=False,capture_factory=lambda path:FakeCapture(count=40,actual=40,fps=10))
            outside.segment=(5.,6.)
            outside.run()
            self.assertEqual(outside.snapshot()['status'],'Video check failed')
            self.assertIn('outside',outside.snapshot()['record_error'])


if __name__=='__main__':unittest.main()
