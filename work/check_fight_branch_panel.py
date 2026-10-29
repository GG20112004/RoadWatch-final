from pathlib import Path
import json
import os
import tempfile
import time
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from shared.evaluation import ROOT
from shared.incidents import sha256_file

script = 'from dashboard.teammate_evaluation_panel import render_teammate_evaluation\nrender_teammate_evaluation()'
app = AppTest.from_string(script, default_timeout=40).run()
assert not app.exception, app.exception
assert not any('hidden' in item.value for item in app.warning), [item.value for item in app.warning]
table = next(item.value for item in app.dataframe if 'Candidate comes from' in item.value)
assert len(table) == 4
positive = table[table['Video']=='fight-demo-review'].iloc[0]
assert positive['Existing fight detector'] == 'Candidate'
assert positive['Teammate pose model'] == 'No candidate'
assert positive['Candidate comes from'] == 'Existing fight detector'
assert positive['First detector confirmation (s)'] == 33.9
assert all(table[table['Video']!='fight-demo-review']['Teammate pose model']=='Unavailable')
assert any('confirmed final' in item.value for item in app.info)
app.selectbox(key='fight_branch_video').set_value('fight-demo-review').run()
assert not app.exception, app.exception
print('Actual-data comparison passed: four aligned inputs, detector-only positive, unavailable pose controls retained.')

confirmation = (ROOT/'storage/teammate_evaluation/model-status.json').resolve()
def changed_status(path):
    return 'changed-for-stale-check' if path == confirmation else sha256_file(path)
with patch('dashboard.fight_branch_panel.sha256_file', side_effect=changed_status):
    stale = AppTest.from_string(script, default_timeout=40).run()
assert not stale.exception, stale.exception
assert any('Fight-branch comparison is hidden' in item.value for item in stale.warning)
print('Final-confirmation byte-change guard passed without modifying files.')

with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, {'ROAD_DEMO_DATABASE': str(Path(directory)/'ui.sqlite3')}):
    camera = AppTest.from_file(str(ROOT/'dashboard/app.py'), default_timeout=40).run()
    assert not camera.exception, camera.exception
    worker = camera.session_state['camera_hub'].workers['Laptop camera']
    assert not worker.thread.is_alive()
    worker.scene_config['teammate_enabled'] = True
    original = worker.snapshot()
    def generated_snapshot():
        return {**original, 'updated_at': time.monotonic(),
                'human_report': {'status': 'Generated numeric UI check', 'people': [
                    {'track_id':'generated-person', 'frames':30,
                     'scores': {'normal':.36, 'fighting':.46, 'fall':.18}, 'window_seconds':8.7}]}}
    worker.snapshot = generated_snapshot
    camera.run()
    assert not camera.exception, camera.exception
    people = next(item.value for item in camera.dataframe if 'Highest-scoring class' in item.value)
    assert people.iloc[0]['Highest-scoring class'] == 'fighting'
    assert people.iloc[0]['Alert score gates'] == 'Below 0.8'
    assert not worker.thread.is_alive()
print('Generated camera-display check passed: highest class is separate from alert gate; no camera started.')
