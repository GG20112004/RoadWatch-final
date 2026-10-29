"""Test helper (Claude, 25 Oct 2026): app-level tests start already signed in, because the dashboard now has a login gate.

The session is seeded on the server side (st.session_state), which a browser cannot set; the gate itself is tested in
test_login.py. Access-log records from these tests go to a temporary file, never to storage/access_log.sqlite3.
"""
import atexit
import os
import shutil
import tempfile

from streamlit.testing.v1 import AppTest

_DIR = tempfile.mkdtemp(prefix='roadwatch-test-access-')
atexit.register(shutil.rmtree, _DIR, ignore_errors=True)
os.environ.setdefault('ROAD_DEMO_ACCESS_LOG', os.path.join(_DIR, 'access_log.sqlite3'))


def signed_in_app(path, role='viewer', **kwargs):
    app = AppTest.from_file(path, **kwargs)
    app.session_state['roadwatch_auth'] = {'username': f'test-{role}', 'role': role}
    return app
