import json
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from shared.evaluation import ROOT
from shared.incidents import sha256_file

report = json.loads((ROOT/'storage/integration/fight-workflow/latest.json').read_text(encoding='utf-8'))
script = 'from dashboard.teammate_evaluation_panel import render_teammate_evaluation\nrender_teammate_evaluation()'
app = AppTest.from_string(script, default_timeout=40).run()
assert not app.exception, app.exception
assert not any('hidden' in item.value for item in app.warning), [item.value for item in app.warning]
assert any('separate test database' in item.value for item in app.info)
assert any('Alarm-code check passed' in item.value for item in app.success)
assert any(item.label == 'Test candidates saved' and item.value == '1' for item in app.metric)
assert any(item.label == 'Verified evidence hashes' and item.value == '1' for item in app.metric)
assert any('mock audio device' in item.value for item in app.caption)
assert report['evidence_checks'][0]['gif_frames'] == 12
checks = next(item.value for item in app.dataframe if 'Check' in item.value and 'Passed' in item.value)
assert checks['Passed'].all()
print('Actual-data workflow panel passed: one isolated candidate/hash/review, alarm checks, derived GIF and explicit mock-audio scope.')

database = (ROOT/report['database']).resolve()
def changed_database(path):
    return 'changed-for-test' if path == database else sha256_file(path)
with patch('dashboard.fight_workflow_panel.sha256_file', side_effect=changed_database):
    stale = AppTest.from_string(script, default_timeout=40).run()
assert not stale.exception, stale.exception
assert any('Fight workflow is hidden' in item.value for item in stale.warning)
assert not any(item.label == 'Test candidates saved' for item in stale.metric)
print('Changed test-database fingerprint hides stale workflow results; no files modified.')
