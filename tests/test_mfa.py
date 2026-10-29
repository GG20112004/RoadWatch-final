"""TOTP authentication, fixed-time validation, and replay protection."""
from datetime import datetime, timezone
from pathlib import Path
import os
import tempfile
import unittest
from unittest.mock import patch

import pyotp

from dashboard import auth


class MFAAuthTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.users_path = self.root / 'auth.json'
        self.log_path = self.root / 'access.sqlite3'
        self.secret = 'JBSWY3DPEHPK3PXP'
        self.now = datetime(2026, 10, 26, 12, 0, 0, tzinfo=timezone.utc)
        auth.set_user('mfa-user', 'correct horse', 'viewer', self.users_path, totp_secret=self.secret)

    def tearDown(self):
        self.temp.cleanup()

    def code_at(self, when):
        return pyotp.TOTP(self.secret).at(when.timestamp())

    def attempt(self, users, code):
        return auth.attempt_login('mfa-user', 'correct horse', users, now=self.now,
                                  path=self.log_path, totp_code=code, users_path=self.users_path)

    def test_correct_code_passes_at_fixed_time(self):
        code = self.code_at(self.now)
        self.assertTrue(auth.verify_totp_code(self.secret, code, self.now))
        role, _ = self.attempt(auth.load_users(self.users_path), code)
        self.assertEqual(role, 'viewer')

    def test_wrong_code_fails(self):
        self.assertFalse(auth.verify_totp_code(self.secret, '000000', self.now))

    def test_wrong_code_is_a_failed_login_and_counts_toward_lockout(self):
        users = auth.load_users(self.users_path)
        for _ in range(auth.LOCK_AFTER):
            role, _ = self.attempt(users, '000000')
            self.assertIsNone(role)
        entries = auth.records(path=self.log_path)
        self.assertEqual(sum(entry['Event'] == 'failed_login' for entry in entries), auth.LOCK_AFTER)
        self.assertEqual(sum(entry['Event'] == 'lockout' for entry in entries), 1)
        self.assertNotIn('000000', str(entries))
        self.assertNotIn(self.secret, str(entries))

    def test_expired_code_fails_outside_valid_window(self):
        expired = self.code_at(datetime(2026, 10, 26, 11, 59, 0, tzinfo=timezone.utc))
        self.assertFalse(auth.verify_totp_code(self.secret, expired, self.now, valid_window=1))

    def test_replaying_a_used_counter_is_rejected(self):
        code = self.code_at(self.now)
        users = auth.load_users(self.users_path)
        first, _ = self.attempt(users, code)
        second, _ = self.attempt(users, code)
        self.assertEqual(first, 'viewer')
        self.assertIsNone(second)
        entries = auth.records(path=self.log_path)
        self.assertEqual([entry['Event'] for entry in entries], ['failed_login', 'login'])
        self.assertNotIn(code, str(entries))

    def test_admin_without_mfa_cannot_sign_in_when_mfa_is_required(self):
        auth.set_user('admin-user', 'correct horse', 'admin', self.users_path)
        with patch.dict(os.environ, {'ROAD_REQUIRE_MFA': '1'}):
            self.assertTrue(auth.mfa_enforced())
            role, message = auth.attempt_login('admin-user', 'correct horse', auth.load_users(self.users_path),
                                               now=self.now, path=self.log_path, users_path=self.users_path)
            self.assertIsNone(role); self.assertIn('MFA is required', message)
            step, _ = auth.password_step('admin-user', 'correct horse', auth.load_users(self.users_path),
                                         now=self.now, path=self.log_path, users_path=self.users_path)
            self.assertIsNone(step)
        self.assertEqual([entry['Event'] for entry in auth.records(path=self.log_path)], ['failed_login', 'failed_login'])

    def test_admin_without_mfa_signs_in_with_password_only_by_default(self):
        auth.set_user('admin-user', 'correct horse', 'admin', self.users_path)
        with patch.dict(os.environ, {'ROAD_REQUIRE_MFA': ''}):
            self.assertFalse(auth.mfa_enforced())
            role, _ = auth.password_step('admin-user', 'correct horse', auth.load_users(self.users_path),
                                         now=self.now, path=self.log_path, users_path=self.users_path)
        self.assertEqual(role, 'admin')
        self.assertEqual([entry['Event'] for entry in auth.records(path=self.log_path)], ['login'])

    def test_mfa_user_still_needs_the_code_with_mfa_optional(self):
        users = auth.load_users(self.users_path)
        with patch.dict(os.environ, {'ROAD_REQUIRE_MFA': ''}):
            # password alone (old one-step call) is refused
            self.assertIsNone(self.attempt(users, None)[0])
            # step 1: right password -> ask for the code, nothing recorded for this step
            step, _ = auth.password_step('mfa-user', 'correct horse', users, now=self.now, path=self.log_path,
                                         users_path=self.users_path)
            self.assertEqual(step, auth.MFA_NEEDED)
            self.assertEqual(len(auth.records(path=self.log_path)), 1)
            # wrong password never reaches the code step
            wrong, message = auth.password_step('mfa-user', 'wrong horse', users, now=self.now, path=self.log_path,
                                                users_path=self.users_path)
            self.assertIsNone(wrong); self.assertEqual(message, 'Wrong username or password.')
            # step 2: wrong code fails, right code signs in, replay is refused
            self.assertIsNone(auth.complete_mfa_login('mfa-user', '000000', users, now=self.now, path=self.log_path,
                                                      users_path=self.users_path)[0])
            code = self.code_at(self.now)
            role, _ = auth.complete_mfa_login('mfa-user', code, users, now=self.now, path=self.log_path,
                                              users_path=self.users_path)
            self.assertEqual(role, 'viewer')
            self.assertIsNone(auth.complete_mfa_login('mfa-user', code, users, now=self.now, path=self.log_path,
                                                      users_path=self.users_path)[0])
        events = [entry['Event'] for entry in auth.records(path=self.log_path)][::-1]
        self.assertEqual(events, ['failed_login', 'failed_login', 'failed_login', 'login', 'failed_login'])
        self.assertNotIn(code, str(auth.records(path=self.log_path)))

    def test_code_step_counts_toward_lockout_and_respects_it(self):
        users = auth.load_users(self.users_path)
        for _ in range(auth.LOCK_AFTER):
            auth.complete_mfa_login('mfa-user', '000000', users, now=self.now, path=self.log_path, users_path=self.users_path)
        role, message = auth.complete_mfa_login('mfa-user', self.code_at(self.now), users, now=self.now,
                                                path=self.log_path, users_path=self.users_path)
        self.assertIsNone(role); self.assertIn('Try again', message)
        step, message = auth.password_step('mfa-user', 'correct horse', users, now=self.now, path=self.log_path,
                                           users_path=self.users_path)
        self.assertIsNone(step); self.assertIn('Try again', message)

    def test_code_step_refuses_users_without_mfa(self):
        auth.set_user('plain', 'correct horse', 'viewer', self.users_path)
        role, _ = auth.complete_mfa_login('plain', '123456', auth.load_users(self.users_path), now=self.now,
                                          path=self.log_path, users_path=self.users_path)
        self.assertIsNone(role)

    def test_admin_with_password_and_code_can_sign_in(self):
        auth.set_user('admin-user', 'correct horse', 'admin', self.users_path, totp_secret=self.secret)
        role, _ = auth.attempt_login('admin-user', 'correct horse', auth.load_users(self.users_path),
                                     now=self.now, path=self.log_path, totp_code=self.code_at(self.now),
                                     users_path=self.users_path)
        self.assertEqual(role, 'admin')


if __name__ == '__main__':
    unittest.main()
