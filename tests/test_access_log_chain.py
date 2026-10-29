"""Integrity checks for the append-only access-log hash chain."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import sqlite3
import tempfile
import unittest

from dashboard import auth


class AccessLogChainTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / 'access.sqlite3'

    def tearDown(self):
        self.temp.cleanup()

    def test_normal_chain_verifies_and_reports_head(self):
        for i in range(4):
            auth.record('login', f'user{i}', True, detail='admin', path=self.path)
        result = auth.verify_chain(self.path)
        head = auth.chain_head(self.path)
        self.assertTrue(result['ok'])
        self.assertEqual(result['checked'], 4)
        self.assertEqual(result['legacy_rows'], 0)
        self.assertEqual(result['head_hash'], head['head_hash'])
        self.assertEqual(head['row_count'], 4)

    def test_editing_a_field_is_detected_at_that_id(self):
        for i in range(3):
            auth.record('login', f'user{i}', True, path=self.path)
        db = sqlite3.connect(self.path)
        db.execute('DROP TRIGGER access_log_no_update')
        db.execute("UPDATE access_log SET username='edited' WHERE id=2")
        db.commit()
        db.close()
        result = auth.verify_chain(self.path)
        self.assertFalse(result['ok'])
        self.assertEqual(result['first_bad_id'], 2)

    def test_deleting_a_middle_row_breaks_following_link(self):
        for i in range(4):
            auth.record('login', f'user{i}', True, path=self.path)
        db = sqlite3.connect(self.path)
        db.execute('DROP TRIGGER access_log_no_delete')
        db.execute('DELETE FROM access_log WHERE id=2')
        db.commit()
        db.close()
        result = auth.verify_chain(self.path)
        self.assertFalse(result['ok'])
        self.assertEqual(result['first_bad_id'], 3)

    def test_legacy_rows_do_not_break_verification(self):
        db = auth.connect(self.path)
        db.execute("INSERT INTO access_log (utc, username, event, success, section, detail) "
                   "VALUES ('2020-01-01T00:00:00+00:00', 'old', 'login', 1, NULL, NULL)")
        db.commit()
        db.close()
        auth.record('login', 'new', True, path=self.path)
        result = auth.verify_chain(self.path)
        self.assertTrue(result['ok'])
        self.assertEqual(result['checked'], 1)
        self.assertEqual(result['legacy_rows'], 1)

    def test_concurrent_writers_keep_chain_valid(self):
        def write(worker):
            for i in range(25):
                auth.record('view', f'user-{worker}', True, detail=str(i), path=self.path)

        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(write, range(4)))
        result = auth.verify_chain(self.path)
        self.assertTrue(result['ok'], result)
        self.assertEqual(result['checked'], 100)
        self.assertEqual(auth.chain_head(self.path)['row_count'], 100)


if __name__ == '__main__':
    unittest.main()
