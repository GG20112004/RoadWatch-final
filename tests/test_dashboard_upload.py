"""ANOMALY DETECTED banner and 'Upload a video as live camera' (Claude, 22 Oct 2026). No model is loaded here."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import cv2
import numpy as np
from streamlit.testing.v1 import AppTest

from dashboard.anomaly_banner import active_anomalies, anomaly_type
from dashboard.live_chart_panel import live_chart_data
from dashboard.summary_panel import live_sources
from dashboard.uploaded_video import (RULE_LABEL, FIGHT_LABEL, PacedVideoCapture, UploadedDetectors, UploadedSource,
                                      UploadedVideoWorker, add_uploaded, extra_label, save_upload)
from shared.demo_catalog import ROOT


def write_video(path, frames=30, fps=10.):
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*'MJPG'), fps, (64, 48))
    for i in range(frames):
        writer.write(np.full((48, 64, 3), i * 8 % 255, np.uint8))
    writer.release()


class BannerTests(unittest.TestCase):
    def test_type_names(self):
        self.assertEqual(anomaly_type('Suspected accident'), 'Accident')
        self.assertEqual(anomaly_type('wrong way candidate'), 'Wrong-way vehicle')
        self.assertEqual(anomaly_type('intrusion candidate'), 'Restricted-zone intrusion')
        self.assertEqual(anomaly_type(f'Fall ({RULE_LABEL})'), f'Fall ({RULE_LABEL})')

    def test_active_while_alarm_lasts_then_clears(self):
        alerts = [{'clock': 100., 'category': 'Suspected accident'}, {'clock': 103., 'category': 'Suspected accident'},
                  {'clock': 104., 'category': 'Suspected fight'}]
        self.assertEqual(active_anomalies(alerts, 99.), [])
        self.assertEqual(active_anomalies(alerts, 104.5), ['Fight', 'Accident'])
        self.assertEqual(active_anomalies(alerts, 107.5), ['Fight', 'Accident'])  # 103 extends the accident alarm
        self.assertEqual(active_anomalies(alerts, 109.5), [])                      # 5 s after the last detection

    def test_banner_renders_and_clears(self):
        app = AppTest.from_string('''
import streamlit as st
from dashboard.anomaly_banner import render_anomaly_banner
render_anomaly_banner([{'clock': 10., 'category': 'Suspected accident'}], st.session_state.get('now', 11.))
''', default_timeout=30).run()
        self.assertTrue(any('ANOMALY DETECTED: Accident' in m.value for m in app.markdown))
        app.session_state['now'] = 16.
        app.run()
        self.assertFalse(any('ANOMALY DETECTED' in m.value for m in app.markdown))


class UploadTests(unittest.TestCase):
    def test_save_upload_keeps_decodable_video_only(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / 'clip.avi'; write_video(source)
            path, duration = save_upload('my clip.avi', source.read_bytes(), root=directory)
            self.assertTrue(path.is_file()); self.assertEqual(path.parent, Path(directory) / 'storage/uploaded_videos')
            self.assertAlmostEqual(duration, 3., places=1)
            with self.assertRaisesRegex(ValueError, 'MP4'):
                save_upload('notes.txt', b'x', root=directory)
            with self.assertRaisesRegex(ValueError, 'decoded'):
                save_upload('broken.mp4', b'not a video', root=directory)
            self.assertEqual(len(list((Path(directory) / 'storage/uploaded_videos').glob('*.mp4'))), 0)

    def test_paced_capture_runs_at_real_time_and_feeds_every_frame(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / 'clip.avi'; write_video(source, frames=30, fps=10.)
            now = [0.]; slept = []
            fed = []
            detectors = SimpleNamespace(finished=False, position=0., feed_frame=lambda f, t: fed.append(t))
            capture = PacedVideoCapture(source, detectors, clock=lambda: now[0],
                                        sleep=lambda s: (slept.append(s), now.__setitem__(0, now[0] + s)))
            self.assertTrue(capture.isOpened())
            self.assertTrue(capture.read()[0]); self.assertEqual(detectors.position, 0.)
            self.assertTrue(capture.read()[0]); self.assertAlmostEqual(slept[-1], .1)  # waits for frame 1 like a camera
            now[0] = 1.05  # inference was slow: frames 2..9 are decoded and fed, frame 10 is returned
            self.assertTrue(capture.read()[0]); self.assertAlmostEqual(detectors.position, 1.0)
            self.assertEqual(len(fed), 11)
            now[0] = 100.
            while capture.read()[0]:
                pass
            self.assertTrue(detectors.finished); self.assertEqual(len(fed), 30)
            capture.release()

    def test_rule_alarm_feeds_the_worker_alert_list(self):
        detectors = UploadedDetectors(('restricted_zone',))
        gate = SimpleNamespace(session='s', alerts=[])
        detectors.worker = SimpleNamespace(alert_gate=gate, name='Video: test')
        frame = np.zeros((90, 160, 3), np.uint8)
        person = {'track_id': 1, 'class_name': 'person', 'box': [.40, .50, .50, .90], 'score': .9}
        for i in range(12):
            detectors.position = i * .2
            detectors.after_infer(frame, [person], 1000. + i * .2)
        self.assertEqual(len(gate.alerts), 1)
        alert = gate.alerts[0]
        self.assertEqual(alert['category'], f'Restricted zone ({RULE_LABEL})')
        self.assertEqual(alert['camera'], 'Video: test')
        rows = detectors.snapshot_rows()
        self.assertEqual(len(rows), 12); self.assertIn('restricted_zone_rule_index', rows[-1])

    def test_own_fight_rows_need_every_frame_and_use_its_label(self):
        detectors = UploadedDetectors(())
        detectors.fight = SimpleNamespace(update=lambda f, t: {'seconds': t, 'score': .9, 'alarm': t >= .2, 'kind': 'fight'})
        gate = SimpleNamespace(session='s', alerts=[])
        detectors.worker = SimpleNamespace(alert_gate=gate, name='V')
        for t in (0., .1, .2):
            detectors.feed_frame(None, t)
        detectors.after_infer(np.zeros((9, 16, 3), np.uint8), [], 5.)
        self.assertEqual(gate.alerts[0]['category'], f'Fight, own trained model ({FIGHT_LABEL})')
        self.assertEqual(detectors.snapshot_rows()[-1]['own_fight_score'], .9)
        self.assertIn('rule-based, demo-tuned, not measured', extra_label('fall'))
        self.assertIn(FIGHT_LABEL, extra_label('fight'))

    def test_uploaded_worker_is_a_camera_source(self):
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / 'incidents.sqlite3'
            from shared.incidents import persist_events
            persist_events(database, [])
            with patch.dict(os.environ, {'ROAD_DEMO_DATABASE': str(database)}):
                from edge.live_monitor import CameraHub
                hub = CameraHub(); hub.add('Laptop camera', 0)
                add_uploaded(hub, 'Video: street', Path(directory) / 'v.mp4', 'street.mp4', ('fall', 'restricted_zone'))
                worker = hub.workers['Video: street']
                self.assertIsInstance(worker, UploadedVideoWorker); self.assertIsNone(worker.models)
                self.assertTrue(worker.window.fall_enabled)  # pose keypoints for the fall rule
                self.assertEqual(live_sources(hub)[1], {'name': 'Video: street', 'kind': 'uploaded video', 'running': False})
                hub.add('USB', 1)  # an uploaded source never collides with webcam indexes
                with self.assertRaisesRegex(ValueError, 'already exists'):
                    add_uploaded(hub, 'Video: street', Path(directory) / 'v.mp4', 'street.mp4')
                with self.assertRaisesRegex(ValueError, 'Unknown'):
                    add_uploaded(hub, 'Other', Path(directory) / 'v.mp4', 'x.mp4', ('mugging',))
                # Extra detector history merges into the snapshot, so banner and chart work unchanged.
                worker.history.append({'clock': 50., 'elapsed_seconds': 1., 'accident_score': .1, 'fight_score': None,
                                       'stalled_index': 0., 'wrong_way_index': 0., 'crowd_index': 0.})
                worker.detectors.history.append({'clock': 50., 'video_seconds': 1., 'own_fight_score': .7, 'fall_rule_index': 40.})
                scores, _ = live_chart_data(worker.snapshot(), now=55.)
                self.assertEqual(set(scores['Model']), {'Accident score', 'Own fight model score', 'Fall rule index ÷ 100'})

    def test_live_monitor_offers_upload_with_labelled_options(self):
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / 'incidents.sqlite3'
            from shared.incidents import persist_events
            persist_events(database, [])
            with patch.dict(os.environ, {'ROAD_DEMO_DATABASE': str(database)}):
                app = AppTest.from_string('''
from dashboard.camera_panel import render_cameras
render_cameras()
''', default_timeout=30).run()
        self.assertFalse(app.exception)
        self.assertIn('Upload a video as live camera', [e.label for e in app.expander])
        self.assertTrue(any('cannot reliably tell whether a clip is genuine' in w.value for w in app.warning))
        self.assertIn('I understand; enable video selection', [c.label for c in app.checkbox])
        self.assertTrue(any(u.disabled for u in app.get('file_uploader')))
        labels = [c.label for c in app.checkbox]
        for kind in ('Restricted zone', 'Fall', 'Crowd surge'):
            self.assertTrue(any(l.startswith(kind) and l.endswith('rule-based, demo-tuned, not measured') for l in labels), kind)
        self.assertTrue(any(l.startswith('Fight, own trained model') for l in labels))
        self.assertFalse(any('Stopped' in l or 'ugging' in l for l in labels))

    def test_refreshed_crowd_clip_gets_browser_playable_copy(self):
        from dashboard.demo_panel import rule_cases
        from dashboard.demo_player import browser_codec, browser_copy
        case = rule_cases()['RULES_crowd_risk/incident.mp4']
        source = ROOT / 'DEMO_VIDEOS' / case['file']
        if browser_codec(source) in ('h264', 'avc1'):
            self.skipTest('Codex pack already H.264')
        copy = browser_copy(case, source)
        self.assertIn(browser_codec(copy), ('h264', 'avc1'))
        frames = []
        for path in (source, copy):
            capture = cv2.VideoCapture(str(path)); frames.append(int(capture.get(cv2.CAP_PROP_FRAME_COUNT))); capture.release()
        self.assertEqual(frames[0], frames[1])  # same frames, so recorded alarm times still line up

    def test_banner_timing_in_demo_player(self):
        node = shutil.which('node')
        if not node:
            self.skipTest('Node.js not installed')
        result = subprocess.run([node, str(ROOT / 'tests/test_anomaly_banner.cjs')], capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == '__main__':
    unittest.main()
