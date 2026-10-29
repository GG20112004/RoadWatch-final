from pathlib import Path
import tempfile
import unittest

from shared.incidents import persist_events
from shared.review import acknowledge, list_incidents, seconds_since_import


class ReviewTests(unittest.TestCase):
    def test_acknowledgement_persists_once(self):
        with tempfile.TemporaryDirectory() as directory:
            db = Path(directory) / 'incidents.sqlite3'
            persist_events(db, [{'event_id': 'test'}])
            self.assertTrue(acknowledge(db, 'test', 'Reviewer A'))
            before = list_incidents(db)[0]
            self.assertFalse(acknowledge(db, 'test', 'Reviewer B'))
            after = list_incidents(db)[0]
            self.assertEqual(before['acknowledgement'], after['acknowledgement'])
            self.assertEqual(after['acknowledgement']['reviewer'], 'Reviewer A')
            self.assertGreaterEqual(seconds_since_import(after), 0)
            persist_events(db, [{'event_id': 'test'}])
            self.assertEqual(list_incidents(db)[0]['acknowledgement'], after['acknowledgement'])

    def test_unknown_event_and_empty_name_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            db = Path(directory) / 'incidents.sqlite3'
            persist_events(db, [{'event_id': 'test'}])
            for event_id, name in [('unknown', 'Reviewer'), ('test', '  ')]:
                with self.assertRaises(ValueError):
                    acknowledge(db, event_id, name)
            self.assertIsNone(list_incidents(db)[0]['acknowledgement'])
