import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from streamlit.testing.v1 import AppTest
from shared.street_video_library import street_videos,ROOT
from edge.video_zone_check import validate_input


class StreetVideoTests(unittest.TestCase):
    def test_prepared_pairs_and_guided_replay_allowlist(self):
        clips=street_videos()
        self.assertEqual(len(clips),16)
        self.assertEqual(len({c['anomaly'] for c in clips.values()}),8)
        for clip in clips.values():
            self.assertLessEqual(clip['duration_seconds'],300)
            self.assertEqual(validate_input(clip['absolute_path'])[1],clip['sha256'])
        self.assertIn('not a stampede',clips['street-crowd_risk-incident']['reference_status'])
        self.assertIn('not a street-only',clips['street-restricted_zone-incident']['limitation'])

    def test_changed_input_and_traversal_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);folder=root/'data/road_demo';(folder/'clips').mkdir(parents=True)
            path=folder/'clips/example.mp4';path.write_bytes(b'original')
            entries=[dict(id=role,anomaly='fight',role=role,path='data/road_demo/clips/example.mp4',sha256=hashlib.sha256(b'original').hexdigest()) for role in ('incident','normal')]
            manifest=folder/'manifest.json';manifest.write_text(json.dumps(dict(schema_version=1,clips=entries)))
            self.assertEqual(len(street_videos(root)),2)
            path.write_bytes(b'changed content')
            with self.assertRaisesRegex(ValueError,'fingerprint'):street_videos(root)
            entries[0]['path']='../../outside.mp4';manifest.write_text(json.dumps(dict(schema_version=1,clips=entries)))
            with self.assertRaisesRegex(ValueError,'escaped'):street_videos(root)

    def test_library_selects_fight_pair_and_explains_proxies(self):
        app=AppTest.from_string('from dashboard.street_video_panel import render_street_library\nrender_street_library()',default_timeout=20).run()
        self.assertFalse(app.exception)
        self.assertEqual(app.selectbox(key='street_library_kind').value,'fight')
        app.radio(key='street_library_role').set_value('normal').run()
        self.assertFalse(app.exception)
        app.selectbox(key='street_library_kind').set_value('crowd_risk').run()
        self.assertTrue(any('not verified crowd crush' in item.value for item in app.warning))
        self.assertTrue(any('source label is never used to trigger an alarm' in item.value for item in app.caption))

    def test_library_handoff_runs_before_tab_widget_instantiation(self):
        app=AppTest.from_string('from dashboard.anomaly_video_panel import render_guided_checks\nrender_guided_checks()',default_timeout=20).run()
        self.assertFalse(app.exception)
        app.button(key='use_street_video').click().run()
        self.assertFalse(app.exception)
        self.assertEqual(app.selectbox(key='anomaly_video_clip').value,'street-fight-incident')
        self.assertEqual(app.session_state['guided_check_kind'],'Actual anomaly video')
