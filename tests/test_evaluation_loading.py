"""Unselected research tabs must not read/hash every saved source on camera edits."""
import unittest
from unittest.mock import patch
from streamlit.testing.v1 import AppTest


class EvaluationLoadingTests(unittest.TestCase):
    def test_only_selected_tab_runs_and_selection_rechecks_its_content(self):
        script='from dashboard.evaluation_panel import render_evaluation\nrender_evaluation()'
        with patch('dashboard.evaluation_panel.render_incident_evaluation') as incidents, \
             patch('dashboard.traffic_evaluation_panel.render_traffic_evaluation') as traffic, \
             patch('dashboard.teammate_evaluation_panel.render_teammate_evaluation') as teammate:
            app=AppTest.from_string(script,default_timeout=10).run()
            self.assertFalse(app.exception)
            incidents.assert_called_once()
            traffic.assert_not_called();teammate.assert_not_called()
            app.session_state['evaluation_view']='Teammate falls and fights'
            app.run()
            self.assertFalse(app.exception)
            teammate.assert_called_once()
            self.assertEqual(incidents.call_count,1)
            traffic.assert_not_called()
            app.session_state['evaluation_view']='Highway and crowd'
            app.run()
            self.assertFalse(app.exception)
            traffic.assert_called_once()
            self.assertEqual(teammate.call_count,1)
