"""Role matrix and authorization audit coverage."""
from pathlib import Path
import tempfile
import unittest

from dashboard import auth
from shared.rbac import ACTIONS, PERMISSIONS, ROLES, can


class RBACTests(unittest.TestCase):
    def test_permission_matrix_matches_the_specification(self):
        view = {'view_live', 'view_alerts', 'view_demo'}
        self.assertEqual(set(ROLES), {'admin', 'operator', 'auditor', 'viewer'})
        self.assertEqual(set(PERMISSIONS['viewer']), view)
        self.assertEqual(set(PERMISSIONS['operator']), view | {
            'acknowledge_alert', 'anchor_evidence', 'verify_evidence'})
        self.assertEqual(set(PERMISSIONS['auditor']), view | {
            'verify_evidence', 'view_access_log', 'verify_log'})
        self.assertEqual(set(PERMISSIONS['admin']), set(ACTIONS))

    def test_unknown_role_and_action_are_denied(self):
        self.assertFalse(can('root', 'view_live'))
        self.assertFalse(can('viewer', 'delete_users'))
        self.assertFalse(can(None, 'view_live'))
        self.assertFalse(can('admin', None))

    def test_denied_action_is_logged_with_action_detail(self):
        with tempfile.TemporaryDirectory() as temp:
            log = Path(temp) / 'access.sqlite3'
            self.assertFalse(auth.check_permission('viewer', 'test-viewer', 'anchor_evidence', path=log))
            entry = auth.records(path=log)[0]
            self.assertEqual(entry['Event'], 'denied')
            self.assertFalse(entry['Success'])
            self.assertEqual(entry['Detail'], 'anchor_evidence')
            self.assertTrue(auth.verify_chain(log)['ok'])


if __name__ == '__main__':
    unittest.main()
