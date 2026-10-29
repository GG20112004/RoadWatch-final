import hashlib
import json
from pathlib import Path
import shutil
import tempfile
from types import SimpleNamespace
import unittest

from streamlit.testing.v1 import AppTest

from dashboard.summary_panel import live_sources
from shared.dashboard_evidence import alert_series, safe_local_file, saved_demo_trace
from shared.demo_catalog import ROOT, demo_catalog, expected_alarm_label, playback_seconds
from shared.model_status import test_reuse_counts


def sha(data):
    return hashlib.sha256(data).hexdigest()


class DemoCatalogTests(unittest.TestCase):
    def test_real_pack_verifies_and_shows_player_times(self):
        clips = {c['file']: c for c in demo_catalog()}
        self.assertEqual(len(clips), 5)
        accident = clips['accident/accident_INCIDENT_t-bone.mp4']
        self.assertIn('1.3 s on the video', expected_alarm_label(accident))
        wrong = clips['wrong_way/wrong_way_INCIDENT_roundabout.mp4']
        # capture clock 15.73 s is frame 135 of the 10 fps file -> 13.5 s on the player
        self.assertAlmostEqual(playback_seconds(wrong, 15.73), 13.5, places=6)
        self.assertIn('13.5 s on the video', expected_alarm_label(wrong))
        self.assertIn('camera clock 15.73', expected_alarm_label(wrong))
        self.assertEqual(expected_alarm_label(clips['wrong_way/wrong_way_NORMAL_traffic.mp4']), 'No alarm expected')
        self.assertIn('experimental', expected_alarm_label(clips['EXPERIMENTAL_possible_weapon/EXPERIMENTAL_handgun_shop_robbery.avi']))

    def test_changed_or_escaping_clip_is_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); (root / 'DEMO_VIDEOS/a').mkdir(parents=True)
            (root / 'DEMO_VIDEOS/a/clip.mp4').write_bytes(b'clip')
            data = {'checked_at_utc': 'x', 'model_versions': {}, 'results': [
                {'file': 'a/clip.mp4', 'sha256': sha(b'other'), 'role': 'normal', 'alarms': [], 'duration_seconds': 1.}]}
            (root / 'DEMO_VIDEOS/verification.json').write_text(json.dumps(data))
            with self.assertRaisesRegex(ValueError, 'fingerprint'):
                demo_catalog(root)
            data['results'][0]['file'] = '../outside.mp4'
            (root / 'DEMO_VIDEOS/verification.json').write_text(json.dumps(data))
            with self.assertRaisesRegex(ValueError, 'outside'):
                demo_catalog(root)
            self.assertIsNone(safe_local_file('../x', root, 'DEMO_VIDEOS'))

    def test_saved_trace_needs_matching_source_and_models(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); run = root / 'storage/integration/road-video-check/R1'; run.mkdir(parents=True)
            (run / 'report.json').write_text(json.dumps({'status': 'Replay complete', 'source_sha256': 'a' * 64,
                'model_versions': {'accident': 'm1'}, 'model_score_samples': [{'video_seconds': 0., 'accident': .1}]}))
            self.assertEqual(len(saved_demo_trace('a' * 64, {'accident': 'm1'}, root)[0]), 1)
            self.assertEqual(saved_demo_trace('a' * 64, {'accident': 'm2'}, root), ([], None))
            self.assertEqual(saved_demo_trace('b' * 64, {'accident': 'm1'}, root), ([], None))

    def test_rule_alert_has_no_invented_trace(self):
        rows, meaning = alert_series({'incident_type': 'Wrong-way candidate'})
        self.assertEqual(rows, []); self.assertIn('no retained', meaning)


class FrontScreenTests(unittest.TestCase):
    def test_live_sources_never_show_stream_urls(self):
        alive = SimpleNamespace(is_alive=lambda: True); dead = SimpleNamespace(is_alive=lambda: False)
        hub = SimpleNamespace(workers={'Gate': SimpleNamespace(source='rtsp://user:secret@cam/1', thread=alive),
                                       'Laptop': SimpleNamespace(source=0, thread=dead)})
        rows = live_sources(hub)
        self.assertEqual(rows[0], {'name': 'Gate', 'kind': 'network stream', 'running': True})
        self.assertEqual(rows[1], {'name': 'Laptop', 'kind': 'webcam 0', 'running': False})
        self.assertNotIn('secret', json.dumps(rows))
        self.assertEqual(live_sources(None), [])

    def test_reuse_counts_read_saved_results_only(self):
        counts = test_reuse_counts()
        self.assertEqual(counts, {'Street fight': 3, 'Traffic-camera accident': 6, 'Street accident': 4})

    def test_front_screen_and_details(self):
        app = AppTest.from_string('''
from dashboard.summary_panel import render_summary, render_summary_details
incidents=[{'acknowledgement':None,'incident_type':'Suspected accident','camera_id':'CAM-1','start_seconds':1.28}]
render_summary(incidents, show_details=False)
render_summary_details(incidents)
''', default_timeout=60).run()
        self.assertFalse(app.exception)
        text = ' '.join(m.value for m in app.markdown)
        self.assertTrue(any('No camera connected' in i.value for i in app.info))
        self.assertTrue(any('1 alert awaiting review' in e.value for e in app.error))
        self.assertIn('Suspected accident · CAM-1 · 1.3 s', text)
        self.assertIn('Accident candidate', text); self.assertIn('Fight candidate', text)
        self.assertIn('Possible weapon: experimental', text)
        labels = [e.label for e in app.expander]
        for wanted in ('Details: every model with counts', 'Test reuse: how often each frozen set was scored',
                       'Experimental: possible weapon', 'Known limits'):
            self.assertIn(wanted, labels)

    def test_demo_mode_plays_without_running_detectors(self):
        app = AppTest.from_string('''
import sys
watched = ('edge.live_monitor', 'edge.road_video_check', 'edge.weapon_detector', 'edge.video_accident', 'ultralytics')
before = {m for m in watched if m in sys.modules}
from dashboard.demo_panel import render_demo_mode
render_demo_mode()
import streamlit as st
# nothing detector-related may be imported by Demo mode itself (other tests may have loaded them earlier)
st.session_state['detectors_loaded'] = any(m in sys.modules and m not in before for m in watched)
''', default_timeout=60).run()
        self.assertFalse(app.exception)
        self.assertFalse(app.session_state['detectors_loaded'])
        self.assertFalse(any('on the video' in i.value for i in app.info))  # no expected-alarm text
        app.selectbox(key='demo_pack_clip').set_value('wrong_way/wrong_way_INCIDENT_roundabout.mp4').run()
        self.assertFalse(app.exception)
        self.assertFalse(any('on the video' in i.value for i in app.info))
        app.selectbox(key='demo_pack_clip').set_value('EXPERIMENTAL_possible_weapon/EXPERIMENTAL_handgun_shop_robbery.avi').run()
        self.assertFalse(app.exception)
        self.assertTrue(any('optional combined weapon-and-crowd review alarm' in w.value for w in app.warning))


if __name__ == '__main__':
    unittest.main()
