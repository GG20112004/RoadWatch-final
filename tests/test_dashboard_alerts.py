"""Audible alert, red banner and real-time charts in the dashboard (Claude, 22 Oct 2026)."""
from pathlib import Path
import shutil
import subprocess
import unittest

from streamlit.testing.v1 import AppTest

from dashboard.demo_player import browser_codec, browser_copy, demo_payload
from dashboard.live_chart_panel import live_chart, live_chart_data
from shared.demo_catalog import ROOT, demo_catalog


class DemoPlayerPayloadTests(unittest.TestCase):
    def setUp(self):
        self.clips = {c['file']: c for c in demo_catalog()}

    def test_alarm_times_are_on_the_player_clock(self):
        wrong = demo_payload(self.clips['wrong_way/wrong_way_INCIDENT_roundabout.mp4'], [], 'u')
        self.assertEqual(len(wrong['alarms']), 1)
        self.assertAlmostEqual(wrong['alarms'][0]['t'], 13.5, places=2)  # not camera clock 15.73
        self.assertIn('wrong way', wrong['alarms'][0]['label'])
        accident = demo_payload(self.clips['accident/accident_INCIDENT_t-bone.mp4'], [])
        self.assertAlmostEqual(accident['alarms'][0]['t'], 1.28, places=2)
        for quiet in ('accident/accident_NORMAL_traffic.mp4', 'wrong_way/wrong_way_NORMAL_traffic.mp4'):
            self.assertEqual(demo_payload(self.clips[quiet], [])['alarms'], [])

    def test_experimental_weapon_never_alarms(self):
        payload = demo_payload(self.clips['EXPERIMENTAL_possible_weapon/EXPERIMENTAL_handgun_shop_robbery.avi'], [])
        self.assertEqual(payload['alarms'], [])
        self.assertEqual(payload['flags'], [1.2, 4.2, 6.9])

    def test_series_use_unchanged_thresholds_and_scale_rules(self):
        clip = {'duration_seconds': 20., 'role': 'incident', 'alarms': [{'seconds': 4., 'category': 'Suspected accident'}]}
        rows = [{'video_seconds': t, 'accident': .1 * t, 'fight': .2, 'wrong_way': 50. * t, 'stalled': 0., 'crowd': None}
                for t in range(3)]
        payload = demo_payload(clip, rows)
        series = {s['key']: s for s in payload['series']}
        self.assertEqual(set(series), {'accident', 'fight', 'wrong_way'})  # all-zero / missing rules are left out
        self.assertEqual(series['accident']['threshold'], .60)
        self.assertEqual(series['fight']['threshold'], .80)
        self.assertEqual(series['wrong_way']['threshold'], 1.)
        self.assertEqual(series['wrong_way']['points'][2], [2, 1.])  # index 100 drawn at 1.0
        self.assertIn('first 2 s', payload['coverage'])

    def test_wrong_way_gets_browser_playable_copy_with_same_frames(self):
        import cv2
        clip = self.clips['wrong_way/wrong_way_INCIDENT_roundabout.mp4']
        self.assertEqual(browser_codec(clip['absolute_path']), 'fmp4')  # original: MPEG-4 Part 2, browsers refuse it
        copy = browser_copy(clip, clip['absolute_path'])
        self.assertNotEqual(Path(copy), clip['absolute_path'])
        self.assertIn(browser_codec(copy), ('h264', 'avc1'))
        counts = []
        for path in (clip['absolute_path'], copy):
            capture = cv2.VideoCapture(str(path))
            counts.append((int(capture.get(cv2.CAP_PROP_FRAME_COUNT)), round(capture.get(cv2.CAP_PROP_FPS), 2)))
            capture.release()
        self.assertEqual(counts[0], counts[1])  # same frames and rate, so 13.5 s on the player still holds
        accident = self.clips['accident/accident_INCIDENT_t-bone.mp4']
        self.assertEqual(browser_copy(accident, accident['absolute_path']), accident['absolute_path'])

    def test_demo_player_html_and_timing(self):
        node = shutil.which('node')
        if not node:
            self.skipTest('Node.js not installed')
        for script in ('test_demo_player.cjs', 'test_alarm.cjs'):
            result = subprocess.run([node, str(ROOT / 'tests' / script)], capture_output=True, text=True, timeout=60)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn('PASS', result.stdout)


class AlarmComponentTests(unittest.TestCase):
    def test_banner_and_sound_controls(self):
        html = (ROOT / 'dashboard/alarm_component/index.html').read_text(encoding='utf-8')
        for text in ('id="banner"', 'role="alert"', 'Sound on', 'Sound off', 'Test sound', 'Silence alarm',
                     'if(fresh.length)showBanner('):
            self.assertIn(text, html)
        # The banner appears for every new alert, before (and independent of) the sound check.
        self.assertLess(html.index('if(fresh.length)showBanner('), html.index('if(fresh.length&&enabled)'))


class LiveChartTests(unittest.TestCase):
    def snapshot(self):
        history = [{'clock': 100. + t, 'elapsed_seconds': t, 'accident_score': .1 * (t % 8), 'fight_score': None if t < 3 else .5,
                    'stalled_index': 0., 'wrong_way_index': 40. if t > 30 else 0., 'crowd_index': 0.} for t in range(41)]
        alerts = [{'id': 's:1', 'camera': 'Gate', 'category': 'Suspected accident', 'clock': 135.},
                  {'id': 's:0', 'camera': 'Gate', 'category': 'Old', 'clock': 101.}]
        return {'history': history, 'alerts': alerts}

    def test_last_30_seconds_with_thresholds_and_alarm_markers(self):
        scores, alarms = live_chart_data(self.snapshot(), now=140.)
        self.assertGreaterEqual(scores['Seconds'].min(), -30); self.assertLessEqual(scores['Seconds'].max(), 0)
        self.assertEqual(set(scores['Model']), {'Accident score', 'Fight score', 'Wrong-way index ÷ 100'})
        self.assertAlmostEqual(scores[scores['Model'] == 'Wrong-way index ÷ 100']['Score'].max(), .4)
        self.assertEqual(alarms.to_dict('records'), [{'Seconds': -5., 'Alarm': 'Suspected accident'}])
        spec = live_chart(scores, alarms).to_dict()
        self.assertEqual(len(spec['layer']), 4)  # score lines + alarm rule, point and label; no threshold lines
        self.assertNotIn([6, 4], [layer['mark'].get('strokeDash') for layer in spec['layer']])

    def test_front_screen_toggle_without_camera(self):
        app = AppTest.from_string('''
from dashboard.live_chart_panel import render_live_chart
render_live_chart(None)
''', default_timeout=60).run()
        self.assertFalse(app.exception)
        self.assertEqual(app.toggle(key='front_show_chart').label, 'Show chart')
        self.assertTrue(any('no camera is running' in c.value for c in app.caption))
        app.toggle(key='front_show_chart').set_value(False).run()
        self.assertFalse(any('no camera is running' in c.value for c in app.caption))


if __name__ == '__main__':
    unittest.main()
