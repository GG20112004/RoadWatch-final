import json
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from shared.evaluation import ROOT
from shared.incidents import sha256_file

report = json.loads((ROOT/'storage/teammate_evaluation/crop-comparison.json').read_text(encoding='utf-8'))
script = 'from dashboard.teammate_evaluation_panel import render_teammate_evaluation\nrender_teammate_evaluation()'
app = AppTest.from_string(script, default_timeout=40).run()
assert not app.exception, app.exception
assert not any('hidden' in message.value for message in app.warning), [message.value for message in app.warning]
table = next(item.value for item in app.dataframe if 'Pose input' in item.value and 'Scored person windows' in item.value)
assert len(table) == 4
for row in report['rows']:
    mode = 'Full image poses' if row['variant'] == 'full-frame' else 'Enlarged person crops'
    shown = table[(table['Interval']==row['interval_id']) & (table['Pose input']==mode)].iloc[0]
    assert shown['Scored person windows'] == row['scored_person_windows']
    assert shown['Accepted person observations'] == row['accepted_person_observations']
assert any('no-fight walking clip' in item.value for item in app.warning)
assert any('6 real cached pose windows' in item.value for item in app.success)
app.selectbox(key='teammate_crop_interval').set_value('restaurant-205.5-216').run()
assert not app.exception, app.exception
scored = next(item.value for item in app.dataframe if 'Pose input' in item.value and 'Window seconds' in item.value)
assert len(scored) == 178
print('Actual-data panel passed: four paired rows, walking-control warning, six-window graph agreement, 178 restaurant scored windows.')

cache_path = (ROOT/report['numeric_cache']['path']).resolve()
def changed_cache(path):
    return 'changed-for-guard-check' if path == cache_path else sha256_file(path)

with patch('dashboard.teammate_crop_panel.sha256_file', side_effect=changed_cache):
    stale = AppTest.from_string(script, default_timeout=40).run()
assert not stale.exception, stale.exception
assert any('crop comparison is hidden' in item.value for item in stale.warning)
assert not any('Pose input' in item.value and 'Scored person windows' in item.value for item in stale.dataframe)
print('Numeric-cache stale guard passed; no data files modified.')
