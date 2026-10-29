"""Street CCTV possible-weapon demo and the SIMULATED ALARM TEST (Claude, 23 Oct 2026). Reads saved results only."""
import json
import re
import shutil
import tempfile
import unittest
from pathlib import Path

from streamlit.testing.v1 import AppTest

from dashboard.weapon_demo import (FLAG_LABEL, INFERENCE, PREVIEW, SIMULATED_KEY, TITLES, WEAPON_KEY, simulated_payload,
                                   weapon_payload, weapon_record)
from shared.demo_catalog import ROOT
from shared.incidents import sha256_file


class WeaponRecordTests(unittest.TestCase):
    def setUp(self):
        try:
            self.inference, self.preview = weapon_record()
        except ValueError as error:
            self.skipTest(f'weapon demo files not present: {error}')

    def test_unchanged_detector_settings(self):
        inf = self.inference
        self.assertEqual(inf['threshold'], 0.30)
        run = sorted((ROOT / 'artifacts/models/weapon').glob('*/report.json'))[-1].parent
        report = json.loads((run / 'report.json').read_text(encoding='utf-8'))
        self.assertTrue(inf['model'].endswith(report['checkpoint_sha256']))  # current weights
        self.assertEqual(inf['source_sha256'], '3021be5d2d496827aedf641edf13d4be214d6d7d60ae8b99c946329bba25af9b')

    def test_candidates_follow_existing_rule(self):
        # A candidate exactly when a box run reaches length 2 (one per episode).
        run, expected = 0, []
        for s in self.inference['samples']:
            run = run + 1 if s['boxes'] else 0
            if run == 2:
                expected.append(s['seconds'])
        self.assertEqual([c['clock'] for c in self.inference['candidates']], expected)
        self.assertTrue(all(b['score'] >= 0.30 for s in self.inference['samples'] for b in s['boxes']))

    def test_demo_only_siren_on_each_recorded_flag(self):
        # Approved by Gowri on 23 Oct for this Demo mode entry only.
        payload = weapon_payload(self.inference, 'u')
        flags = [c['clock'] for c in self.inference['candidates']]
        self.assertEqual(payload['flags'], flags)
        self.assertEqual([a['t'] for a in payload['alarms']], flags)
        self.assertEqual(len({a['id'] for a in payload['alarms']}), len(flags))
        self.assertTrue(all(a['marker'] is False and 'EXPERIMENTAL' in a['type'] for a in payload['alarms']))
        self.assertIn('EXPERIMENTAL', payload['bannerPrefix'] + payload['alarms'][0]['type'])
        self.assertNotIn('ANOMALY DETECTED', payload['bannerPrefix'])
        self.assertIn('not a verified detection', payload['bannerNote'])
        self.assertEqual(payload['flagLabel'], FLAG_LABEL)
        self.assertNotIn('simulated', payload)

    def test_live_path_still_never_alarms_on_weapon_boxes(self):
        source = (ROOT / 'edge/road_video_check.py').read_text(encoding='utf-8')
        self.assertIn('not passed to the alarm gate', source)
        self.assertNotIn('weapon', (ROOT / 'dashboard/uploaded_video.py').read_text(encoding='utf-8').lower())
        self.assertNotIn('weapon', (ROOT / 'edge/live_monitor.py').read_text(encoding='utf-8').lower())

    def test_tampered_files_are_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            for rel in (INFERENCE, PREVIEW, str(Path(PREVIEW).with_suffix('.json'))):
                (Path(directory) / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(ROOT / rel, Path(directory) / rel)
            weapon_record(directory)
            path = Path(directory) / INFERENCE
            path.write_text(path.read_text(encoding='utf-8').replace('"threshold": 0.3', '"threshold": 0.2'), encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'differ'):
                weapon_record(directory)


class SimulatedAlarmTests(unittest.TestCase):
    def test_payload_has_no_detections(self):
        payload = simulated_payload('u', 21.5)
        self.assertTrue(payload['simulated'])
        self.assertEqual((payload['alarms'], payload['flags'], payload['series']), ([], [], []))

    def test_player_never_words_it_as_a_detection(self):
        html = (ROOT / 'dashboard/demo_player_component/index.html').read_text(encoding='utf-8')
        branch = html.split('if(args.simulated){')[1].split('banner.classList.remove')[0]
        self.assertIn('SIMULATED ALARM TEST — not a detection', branch)
        self.assertNotIn('ANOMALY DETECTED', branch)
        self.assertIn('id="simulate"', html)
        self.assertRegex(html, re.escape("$('simulate').hidden=!args.simulated"))


class DemoModeEntriesTests(unittest.TestCase):
    def test_both_entries_render(self):
        app = AppTest.from_string('''
from dashboard.demo_panel import render_demo_mode
render_demo_mode()
''', default_timeout=60).run()
        options = app.selectbox(key='demo_pack_clip').options  # displayed titles
        self.assertIn(TITLES[WEAPON_KEY], options); self.assertIn(TITLES[SIMULATED_KEY], options)
        app.selectbox(key='demo_pack_clip').set_value(SIMULATED_KEY).run()
        self.assertFalse(app.exception)
        self.assertTrue(any('NOT a detection' in e.value for e in app.error))
        app.selectbox(key='demo_pack_clip').set_value(WEAPON_KEY).run()
        self.assertFalse(app.exception)
        if (ROOT / PREVIEW).is_file():
            self.assertTrue(any('demo-only siren' in w.value and 'never alarm' in w.value for w in app.warning))


if __name__ == '__main__':
    unittest.main()
