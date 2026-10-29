import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest
from shared.demo_readiness import MODEL_GROUPS,alarm_status,camera_status,collect_readiness


def worker(updated=99,status='Monitoring',running=True,error=None):
    return SimpleNamespace(source='rtsp://private-user:secret-password@example.test/stream',
        thread=SimpleNamespace(is_alive=lambda:running),
        scene_config={'fall_enabled':True,'traffic':{'crowd_enabled':True}},
        snapshot=lambda:{'status':status,'updated_at':updated,'fps':3.2,'record_error':error})


class DemoReadinessTests(unittest.TestCase):
    def test_empty_core_files_block_presence_but_optional_missing_files_do_not(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            for _,core,paths in MODEL_GROUPS:
                if core:
                    for relative in paths:
                        file=root/relative;file.parent.mkdir(parents=True,exist_ok=True);file.write_bytes(b'fixture')
            result=collect_readiness(root)
            self.assertEqual(result['core_groups_present'],3)
            self.assertEqual(result['fresh_cameras'],0)
            self.assertIsNone(result['accuracy_target_achieved'])
            self.assertTrue(all(not row['files_present'] for row in result['model_files'] if not row['core']))
            (root/'artifacts/models/fight/temporal_classifier.onnx.data').write_bytes(b'')
            result=collect_readiness(root)
            self.assertEqual(result['core_groups_present'],2)
            self.assertEqual(next(r for r in result['model_files'] if r['name']=='Fight detector')['missing_files'],
                             ['artifacts/models/fight/temporal_classifier.onnx.data'])

    def test_stale_future_stopped_or_bad_clock_cannot_claim_fresh_camera(self):
        hub=SimpleNamespace(workers={'Fresh':worker(),'Stale':worker(90),
            'Future':worker(101),'Stopped':worker(running=False),
            'Bad clock':worker(True),'Disconnected':worker(status='Camera disconnected'),
            'Write error':worker(error='Storage failed')})
        rows=camera_status(hub,now=100)
        self.assertEqual([r['name'] for r in rows if r['fresh_frames']],['Fresh','Write error'])
        self.assertEqual(rows[0]['enabled_checks'],['Pose fall rule','Crowd index'])
        self.assertTrue(rows[-1]['storage_error'])
        self.assertIsNone(rows[1]['processing_fps'])
        self.assertNotIn('secret-password',json.dumps(rows))
        self.assertNotIn('rtsp:',json.dumps(rows))

    def test_browser_audio_state_is_a_report_not_a_speaker_test(self):
        for malformed in (None,{}, {'enabled':'yes','latched':False}):
            self.assertFalse(alarm_status(malformed)['reported'])
        self.assertEqual(alarm_status({'enabled':False,'latched':True})['label'],'Latched — browser report')
        self.assertEqual(alarm_status({'enabled':True,'latched':False})['label'],'Enabled — browser report')
        self.assertEqual(alarm_status({'enabled':False,'latched':False})['label'],'Off — browser report')

    def test_dashboard_exposes_missing_models_and_unknown_browser_status(self):
        script='from dashboard.progress_panel import render_project_progress\nrender_project_progress()'
        with tempfile.TemporaryDirectory() as directory,patch('dashboard.progress_panel.ROOT',Path(directory)):
            app=AppTest.from_string(script,default_timeout=15).run()
        self.assertFalse(app.exception)
        values={m.label:m.value for m in app.metric}
        self.assertEqual(values['Core model file groups'],'0/3 present')
        self.assertEqual(values['Alarm sound state'],'Not reported by browser')
        self.assertEqual(values['Emergency dispatch'],'Simulation only')
        self.assertTrue(any('missing or empty' in item.value for item in app.warning))
        features=next(d.value for d in app.dataframe if 'Feature' in d.value)
        self.assertEqual(features.loc[features['Feature']=='Mugging','Implementation status'].iloc[0],'Manual review only')
        self.assertTrue(any('owner-reported 80%' in item.value for item in app.info))

    def test_dashboard_freshness_and_evidence_error_remain_distinct(self):
        script='from dashboard.progress_panel import render_project_progress\nrender_project_progress()'
        app=AppTest.from_string(script,default_timeout=15)
        app.session_state['camera_hub']=SimpleNamespace(workers={'Fresh':worker(error='test error'),'Stale':worker(90)})
        app.session_state['live_alarm']={'enabled':False,'latched':True}
        with patch('dashboard.progress_panel.collect_readiness',
                   side_effect=lambda root,hub,alarm:collect_readiness(root,hub,alarm,now=100)):
            app.run()
        self.assertFalse(app.exception)
        values={m.label:m.value for m in app.metric}
        self.assertEqual(values['Cameras with fresh frames'],'1/2')
        self.assertEqual(values['Alarm sound state'],'Latched — browser report')
        self.assertTrue(any('evidence write error' in item.value for item in app.warning))
        self.assertTrue(any('does not prove audible sound' in item.value for item in app.caption))
