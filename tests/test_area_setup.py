import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest
from auth_test_support import signed_in_app  # dashboard login gate (25 Oct 2026)

from edge.demo_traffic import run_check
from shared.scene_config import get_scene_config

APP = Path(__file__).resolve().parents[1] / 'dashboard/app.py'


class AreaSetupTests(unittest.TestCase):
    def test_unconfirmed_camera_can_preview_but_cannot_enable_saved_rules(self):
        from io import BytesIO
        from PIL import Image
        from dashboard.area_preview import preview_areas
        # Off areas must still appear within the image grid, not only in the legend.
        with Image.open(BytesIO(preview_areas())) as image:
            colors = set(image.crop((58, 84, 667, 427)).get_flattened_data())
            self.assertIn((85, 170, 250), colors)
            self.assertIn((245, 190, 55), colors)
        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, {'ROAD_DEMO_DATABASE': str(Path(directory)/'db.sqlite3')}):
            database = Path(directory)/'db.sqlite3'
            app = signed_in_app(str(APP), default_timeout=10).run()
            next(c for c in app.checkbox if c.label == 'Enable wrong-way monitoring').check()
            next(c for c in app.button if c.label == 'Preview highway and crowd areas').click().run()
            self.assertFalse(app.exception)
            self.assertFalse(app.error)
            self.assertFalse(app.session_state['traffic_draft_Laptop camera']['fixed_camera'])
            self.assertNotIn('traffic', get_scene_config(database, 'Laptop camera'))
            next(c for c in app.button if c.label == 'Save highway and crowd rules').click().run()
            self.assertTrue(any('Confirm a fixed camera' in e.value for e in app.error))
            self.assertNotIn('traffic', get_scene_config(database, 'Laptop camera'))

    def test_highway_draft_does_not_apply_until_saved(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, {'ROAD_DEMO_DATABASE': str(Path(directory)/'db.sqlite3')}):
            database = Path(directory)/'db.sqlite3'
            app = signed_in_app(str(APP), default_timeout=10).run()
            next(c for c in app.checkbox if c.label == 'This is a fixed camera (no panning or shaking)').check()
            next(c for c in app.checkbox if c.label == 'Enable wrong-way monitoring').check()
            next(c for c in app.checkbox if c.label == 'Enable experimental crowd-risk monitoring').check()
            next(c for c in app.slider if c.label == 'Lane left / right').set_value((.15, .6))
            next(c for c in app.selectbox if c.label == 'Expected traffic direction in the image').select('Up')
            next(c for c in app.button if c.label == 'Preview highway and crowd areas').click().run()
            self.assertFalse(app.exception)
            hub = app.session_state['camera_hub']
            self.assertFalse(hub.workers['Laptop camera'].traffic_rules.config['wrong_way_enabled'])
            self.assertNotIn('traffic', get_scene_config(database, 'Laptop camera'))
            self.assertTrue(any('Draft preview' in c.value for c in app.caption))
            next(c for c in app.button if c.label == 'Save highway and crowd rules').click().run()
            self.assertFalse(app.exception)
            saved = get_scene_config(database, 'Laptop camera')['traffic']
            self.assertEqual(saved['lane'], [.15, .1, .6, .95])
            self.assertEqual(saved['direction'], 'Up')
            self.assertTrue(saved['crowd_enabled'])
            self.assertNotIn('traffic_draft_Laptop camera', app.session_state)

    def test_zone_draft_preserves_saved_configuration_and_invalid_area_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, {'ROAD_DEMO_DATABASE': str(Path(directory)/'db.sqlite3')}):
            database = Path(directory)/'db.sqlite3'
            app = signed_in_app(str(APP), default_timeout=10).run()
            next(c for c in app.checkbox if c.label == 'Enable restricted-zone monitoring').check()
            next(c for c in app.slider if c.label == 'Zone left / right').set_value((.2, .4))
            next(c for c in app.button if c.label == 'Preview restricted zone').click().run()
            self.assertFalse(app.exception)
            self.assertIsNone(get_scene_config(database, 'Laptop camera')['zone'])
            self.assertEqual(app.session_state['zone_draft_Laptop camera']['rectangle'], [.2, .3, .4, .9])
            next(c for c in app.slider if c.label == 'Zone left / right').set_value((.4, .4))
            next(c for c in app.button if c.label == 'Preview restricted zone').click().run()
            self.assertFalse(app.exception)
            self.assertTrue(any('width and height' in c.value for c in app.error))
            self.assertIsNone(get_scene_config(database, 'Laptop camera')['zone'])

    def test_numeric_check_is_isolated_and_generated_records_are_labelled(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            report = run_check(root)
            self.assertEqual(len(report['scenarios']), 8)
            self.assertTrue(all(row['passed'] for row in report['scenarios']))
            self.assertEqual(report['verified_evidence_hashes'], 3)
            self.assertEqual(report['completed_local_response_simulations'], 4)
            self.assertEqual(report['camera_state_isolation']['camera_candidates'], [1, 0])
            from shared.review import list_incidents
            events = list_incidents(root/'storage/incidents.sqlite3')
            self.assertTrue(all(e['mode'] == 'generated numeric replay' for e in events))


if __name__ == '__main__':
    unittest.main()
