"""Local demo login gate and access record (Claude, 25 Oct 2026)."""
from datetime import timedelta
import os
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch
import pyotp

from streamlit.testing.v1 import AppTest

from dashboard import auth
from shared.incidents import persist_events

APP = Path(__file__).resolve().parents[1] / 'dashboard/app.py'
ADMIN_PW, VIEWER_PW = 'correct horse 11', 'viewer pass 22'


class AuthCoreTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory(); d = Path(self.dir.name)
        self.users_file, self.log = d / 'auth.json', d / 'access.sqlite3'
        self.admin_secret = pyotp.random_base32()
        auth.set_user('gowri', ADMIN_PW, 'admin', self.users_file, totp_secret=self.admin_secret)
        auth.set_user('friend', VIEWER_PW, 'viewer', self.users_file)
        self.users = auth.load_users(self.users_file)

    def tearDown(self):
        self.dir.cleanup()

    def login(self, name, pw, now=None):
        code = pyotp.TOTP(self.admin_secret).at((now or auth.utc_now()).timestamp()) if name == 'gowri' and pw == ADMIN_PW else None
        return auth.attempt_login(name, pw, self.users, now=now, path=self.log,
                                  totp_code=code, users_path=self.users_file)

    def test_users_file_holds_only_salted_hashes(self):
        text = self.users_file.read_text(encoding='utf-8')
        self.assertNotIn(ADMIN_PW, text); self.assertNotIn(VIEWER_PW, text)
        self.assertEqual(self.users['gowri']['algorithm'], 'pbkdf2_sha256')
        self.assertNotEqual(self.users['gowri']['salt'], self.users['friend']['salt'])
        with self.assertRaises(ValueError):
            auth.set_user('x', 'short', 'admin', self.users_file)
        with self.assertRaises(ValueError):
            auth.set_user('x', 'long enough pw', 'owner', self.users_file)

    def test_correct_and_wrong_password(self):
        self.assertEqual(self.login('gowri', ADMIN_PW)[0], 'admin')
        self.assertEqual(self.login('friend', VIEWER_PW)[0], 'viewer')
        role, message = self.login('gowri', 'wrong password')
        self.assertIsNone(role); self.assertEqual(message, 'Wrong username or password.')
        self.assertIsNone(self.login('nobody', ADMIN_PW)[0])  # same message for unknown users
        events = [(r['Username'], r['Event'], r['Success']) for r in auth.records(path=self.log)][::-1]
        self.assertEqual(events, [('gowri', 'login', True), ('friend', 'login', True), ('gowri', 'failed_login', False),
                                  ('nobody', 'failed_login', False)])

    def test_missing_users_file(self):
        self.assertIsNone(auth.load_users(Path(self.dir.name) / 'missing.json'))

    def test_lockout_after_five_wrong_attempts_for_30_seconds(self):
        t0 = auth.utc_now()
        for i in range(4):
            self.assertIn('Wrong', self.login('gowri', 'nope', t0 + timedelta(seconds=i))[1])
        role, message = self.login('gowri', 'nope', t0 + timedelta(seconds=4))
        self.assertIsNone(role); self.assertIn('locked for 30 s', message)
        role, message = self.login('gowri', ADMIN_PW, t0 + timedelta(seconds=10))  # right password, still locked
        self.assertIsNone(role); self.assertIn('Try again', message)
        self.assertEqual(self.login('friend', VIEWER_PW, t0 + timedelta(seconds=10))[0], 'viewer')  # other users unaffected
        self.assertEqual(self.login('gowri', ADMIN_PW, t0 + timedelta(seconds=35))[0], 'admin')
        events = [r['Event'] for r in auth.records('gowri', path=self.log)]
        self.assertEqual(events.count('lockout'), 1)

    def test_attempts_during_lockout_do_not_start_a_new_lockout(self):
        t0 = auth.utc_now()
        for i in range(5):
            self.login('gowri', 'nope', t0 + timedelta(seconds=i))
        for i in range(6):
            self.login('gowri', 'nope', t0 + timedelta(seconds=10 + i))  # all while locked
        self.assertIn('Wrong', self.login('gowri', 'nope', t0 + timedelta(seconds=40))[1])  # count restarted

    def test_log_is_append_only_and_never_holds_passwords_or_hashes(self):
        t0 = auth.utc_now()
        self.login('gowri', ADMIN_PW, t0); self.login('gowri', VIEWER_PW, t0)       # success + wrong password
        for i in range(5):
            self.login('friend', ADMIN_PW, t0 + timedelta(seconds=i))             # wrong passwords -> lockout
        self.login('friend', VIEWER_PW, t0 + timedelta(seconds=6))                # correct password while locked
        auth.record('logout', 'gowri', True, path=self.log)
        blob = self.log.read_bytes().decode('latin-1')
        for name in ('gowri', 'friend'):
            for secret in (self.users[name]['hash'], self.users[name]['salt']):
                self.assertNotIn(secret, blob)
        self.assertNotIn(ADMIN_PW, blob); self.assertNotIn(VIEWER_PW, blob)
        self.assertEqual({r['Event'] for r in auth.records(path=self.log)}, {'login', 'failed_login', 'lockout', 'logout'})
        db = sqlite3.connect(self.log)
        with self.assertRaises(sqlite3.DatabaseError):
            db.execute("UPDATE access_log SET username='x'")
        with self.assertRaises(sqlite3.DatabaseError):
            db.execute('DELETE FROM access_log')
        db.close()
        self.assertEqual(len(auth.file_sha256(self.log)), 64)


class LoginGateAppTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory(); d = Path(self.dir.name)
        self.env = {'ROAD_DEMO_AUTH': str(d / 'auth.json'), 'ROAD_DEMO_ACCESS_LOG': str(d / 'access.sqlite3'),
                    'ROAD_DEMO_DATABASE': str(d / 'incidents.sqlite3')}
        persist_events(Path(self.env['ROAD_DEMO_DATABASE']), [])
        self.patch = patch.dict(os.environ, self.env); self.patch.start()

    def tearDown(self):
        self.patch.stop(); self.dir.cleanup()

    def app(self):
        return AppTest.from_file(str(APP), default_timeout=30).run()

    def sign_in(self, app, name, pw):
        """Two-step form: username + password; the code step appears only for a user with MFA."""
        app.text_input[0].set_value(name); app.text_input[1].set_value(pw)
        app.button[0].click().run()
        if any(t.label == 'Authenticator code' for t in app.text_input):
            secret = auth.load_users()[name]['totp_secret']
            app.text_input[0].set_value(pyotp.TOTP(secret).now())
            next(b for b in app.button if b.label == 'Verify code').click().run()
        return app

    def test_login_form_has_no_code_box_and_non_mfa_user_signs_in_with_password_only(self):
        auth.set_user('friend', VIEWER_PW, 'viewer'); auth.set_user('boss', ADMIN_PW, 'admin')
        with patch.dict(os.environ, {'ROAD_REQUIRE_MFA': ''}):
            app = self.app()
            self.assertEqual([t.label for t in app.text_input], ['Username', 'Password'])
            app.text_input[0].set_value('boss'); app.text_input[1].set_value(ADMIN_PW); app.button[0].click().run()
            self.assertFalse(app.exception)
            self.assertIn('Access log', [t.label for t in app.tabs])
            self.assertTrue(any('Signed in as **boss** (admin)' in m.value for m in app.sidebar.markdown))
        self.assertEqual(auth.records('boss')[-1]['Event'], 'login')

    def test_mfa_user_must_enter_the_code(self):
        secret = pyotp.random_base32()
        auth.set_user('gowri', ADMIN_PW, 'admin', totp_secret=secret)
        app = self.app()
        app.text_input[0].set_value('gowri'); app.text_input[1].set_value(ADMIN_PW); app.button[0].click().run()
        self.assertEqual(len(app.tabs), 0)  # right password alone does not open the dashboard
        self.assertEqual([t.label for t in app.text_input], ['Authenticator code'])
        app.text_input[0].set_value('000000'); next(b for b in app.button if b.label == 'Verify code').click().run()
        self.assertEqual(len(app.tabs), 0)
        self.assertTrue(any('authentication code' in e.value for e in app.error))
        app.text_input[0].set_value(pyotp.TOTP(secret).now())
        next(b for b in app.button if b.label == 'Verify code').click().run()
        self.assertIn('Access log', [t.label for t in app.tabs])
        self.assertEqual([r['Event'] for r in auth.records('gowri')][::-1][:2], ['failed_login', 'login'])

    def test_code_step_back_button_returns_to_password_form(self):
        auth.set_user('gowri', ADMIN_PW, 'admin', totp_secret=pyotp.random_base32())
        app = self.app()
        app.text_input[0].set_value('gowri'); app.text_input[1].set_value(ADMIN_PW); app.button[0].click().run()
        next(b for b in app.button if b.label == 'Back').click().run()
        self.assertEqual([t.label for t in app.text_input], ['Username', 'Password'])

    def test_admin_without_mfa_is_refused_when_mfa_is_switched_back_on(self):
        auth.set_user('boss', ADMIN_PW, 'admin')
        with patch.dict(os.environ, {'ROAD_REQUIRE_MFA': '1'}):
            app = self.sign_in(self.app(), 'boss', ADMIN_PW)
            self.assertEqual(len(app.tabs), 0)
            self.assertTrue(any('MFA is required' in e.value for e in app.error))

    def test_missing_auth_file_shows_setup_message_and_nothing_else(self):
        app = self.app()
        self.assertFalse(app.exception)
        self.assertTrue(any('set_login.ps1' in e.value for e in app.error))
        self.assertEqual(len(app.tabs), 0)

    def test_login_flow_admin_sees_access_log_viewer_does_not(self):
        auth.set_user('gowri', ADMIN_PW, 'admin', totp_secret=pyotp.random_base32())
        auth.set_user('friend', VIEWER_PW, 'viewer')
        app = self.app()
        self.assertEqual(len(app.tabs), 0)  # nothing behind the gate before login
        self.sign_in(app, 'gowri', 'bad password')
        self.assertTrue(any('Wrong username or password' in e.value for e in app.error))
        self.assertEqual(len(app.tabs), 0)
        self.sign_in(app, 'gowri', ADMIN_PW)
        self.assertFalse(app.exception)
        labels = [t.label for t in app.tabs]
        self.assertIn('Access log', labels)
        self.assertTrue(any('Signed in as **gowri** (admin)' in m.value for m in app.sidebar.markdown))
        viewer = self.sign_in(self.app(), 'friend', VIEWER_PW)
        self.assertNotIn('Access log', [t.label for t in viewer.tabs])
        self.assertIn('Demo mode', [t.label for t in viewer.tabs])
        events = [(r['Username'], r['Event']) for r in auth.records()][::-1]
        self.assertIn(('gowri', 'failed_login'), events); self.assertIn(('gowri', 'login'), events)
        self.assertIn(('friend', 'login'), events)
        self.assertTrue(any(r['Event'] == 'view' and r['Section'] == 'Live monitor' for r in auth.records('gowri')))

    def test_logout_records_and_returns_to_gate(self):
        auth.set_user('gowri', ADMIN_PW, 'admin', totp_secret=pyotp.random_base32())
        app = self.sign_in(self.app(), 'gowri', ADMIN_PW)
        next(b for b in app.sidebar.button if b.label == 'Log out').click().run()
        self.assertEqual(len(app.tabs), 0)
        self.assertEqual(auth.records('gowri')[0]['Event'], 'logout')
        # One full page reload is requested so nothing from the dashboard stays in the same browser tab.
        reloads = [e for e in app.get('iframe') if 'location.reload' in str(e.proto)]
        self.assertEqual(len(reloads), 1)
        app.run()  # a later rerun on the sign-in page does not reload again
        self.assertEqual([e for e in app.get('iframe') if 'location.reload' in str(e.proto)], [])

    def test_render_access_log_refuses_viewers(self):
        page = AppTest.from_string('''
from dashboard.login_panel import render_access_log
render_access_log({'username': 'friend', 'role': 'viewer'})
''', default_timeout=30).run()
        self.assertTrue(any('Only admin and auditor users' in e.value for e in page.error))
        self.assertEqual(len(page.dataframe), 0)


if __name__ == '__main__':
    unittest.main()
