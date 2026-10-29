"""Codex's own-model and rule demo pairs wired into Demo mode (Claude, 22 Oct 2026). Reads saved traces only."""
import unittest

from streamlit.testing.v1 import AppTest

from dashboard.demo_panel import rule_cases
from dashboard.demo_player import rule_payload
from edge.rules_runner import playback_alerts, run_case
from shared.demo_catalog import demo_catalog

NEW_FILES = ['OWN_MODEL_fight/incident.mp4', 'OWN_MODEL_fight/normal.mp4', 'RULES_restricted_zone/incident.mp4',
             'RULES_restricted_zone/normal.mp4', 'RULES_fall/incident.mp4', 'RULES_fall/normal.mp4',
             'RULES_crowd_risk/incident.mp4', 'RULES_crowd_risk/normal.mp4']


class RulePayloadTests(unittest.TestCase):
    def payload(self, case_id, duration=60.):
        return rule_payload(run_case(case_id), playback_alerts(case_id, duration), duration, 'u')

    def test_four_pairs_listed(self):
        self.assertEqual(sorted(rule_cases()), sorted(NEW_FILES))

    def test_alarm_times_and_ids_on_player_clock(self):
        # Codex refreshed the crowd pair on 22 Oct (MOT20-04), so its recorded times come from the manifest.
        expected = {'fight-incident': [12.5], 'fall-incident': [17.2],
                    'crowd_risk-incident': rule_cases()['RULES_crowd_risk/incident.mp4']['expected_alarm_seconds'],
                    'restricted_zone-incident': [29.8, 32.6, 34.8, 37.4, 38.4, 40.8, 49.8]}
        for case_id, times in expected.items():
            alarms = self.payload(case_id)['alarms']
            self.assertEqual([a['t'] for a in alarms], times)
            self.assertEqual(len({a['id'] for a in alarms}), len(times))  # stable, distinct IDs for the latch
            self.assertTrue(all(a['id'].startswith('demo-rule:' + case_id) for a in alarms))
        for case_id in ('fight-normal', 'restricted_zone-normal', 'fall-normal', 'crowd_risk-normal'):
            self.assertEqual(self.payload(case_id)['alarms'], [])

    def test_fight_score_and_rule_index_kept_distinct(self):
        fight = self.payload('fight-incident')['series'][0]
        self.assertIn('fight model score', fight['label']); self.assertEqual(fight['threshold'], .50)
        fall = self.payload('fall-incident')['series'][0]
        self.assertIn('rule index', fall['label']); self.assertEqual(fall['threshold'], 1.)
        self.assertIsNone(fall['points'][0][1])  # None gaps preserved, not drawn as zero
        self.assertTrue(all(v is None or 0 <= v <= 1.0000001 for _, v in fall['points']))


class DemoModeTests(unittest.TestCase):
    def test_new_pairs_play_without_loading_models(self):
        app = AppTest.from_string('''
import sys
watched = ('edge.rules_fight', 'edge.rules_extract', 'edge.live_monitor', 'ultralytics', 'torch')
before = {m for m in watched if m in sys.modules}
from dashboard.demo_panel import render_demo_mode
render_demo_mode()
import streamlit as st
st.session_state['models_loaded'] = sorted(m for m in watched if m in sys.modules and m not in before)
''', default_timeout=60).run()
        self.assertFalse(app.exception)
        # The status table was removed from Demo mode on request (23 Oct 2026).
        self.assertFalse(any('What each anomaly' in m.value for m in app.markdown))
        for file in ('OWN_MODEL_fight/incident.mp4', 'RULES_restricted_zone/incident.mp4', 'RULES_fall/incident.mp4',
                     'RULES_crowd_risk/incident.mp4', 'RULES_fall/normal.mp4'):
            app.selectbox(key='demo_pack_clip').set_value(file).run()
            self.assertFalse(app.exception, file)
            self.assertFalse(any('on the video' in i.value or 'No alarm expected' in i.value for i in app.info), file)
            self.assertEqual(app.session_state['models_loaded'], [], file)
        self.assertTrue(any('rule-based, demo-tuned, not measured' in c.value for c in app.caption))


if __name__ == '__main__':
    unittest.main()
