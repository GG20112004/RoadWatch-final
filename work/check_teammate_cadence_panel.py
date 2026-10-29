import json
from unittest.mock import patch
from streamlit.testing.v1 import AppTest
from shared.evaluation import ROOT
from shared.incidents import sha256_file

report = json.loads((ROOT/'storage/teammate_evaluation/cadence-comparison.json').read_text(encoding='utf-8'))
app = AppTest.from_string('from dashboard.teammate_evaluation_panel import render_teammate_evaluation\nrender_teammate_evaluation()', default_timeout=30).run()
assert not app.exception, app.exception
assert not any('hidden' in item.value for item in app.warning), [item.value for item in app.warning]
tables = [item.value for item in app.dataframe]
comparison = next(t for t in tables if 'Sampling' in t and 'Scored person windows' in t)
assert len(comparison) == 8
for row in report['rows']:
    label = 'Current cadence' if row['variant']=='current-3.2fps' else 'Every third source frame'
    displayed = comparison[(comparison['Video']==row['id']) & (comparison['Sampling']==label)].iloc[0]
    assert displayed['Scored person windows'] == row['scored_person_windows']
    assert displayed['Fight candidates'] == row['candidate_counts']['fight']
app.selectbox(key='teammate_eval_video').set_value('fight-demo-review')
app.selectbox(key='teammate_cadence_video').set_value('fight-demo-review')
app.run()
assert not app.exception, app.exception
tables = [item.value for item in app.dataframe]
scored = next(t for t in tables if 'Sampling' in t and 'Window seconds' in t)
expected = sum(r['scored_person_windows'] for r in report['rows'] if r['id']=='fight-demo-review')
assert len(scored) == expected
assert any('unknown' in item.value.lower() for item in app.info)
assert any('training cadence is unconfirmed' in item.value for item in app.info)
print(f'Actual-data dashboard passed: 8 comparison rows, {expected} scored fight-demo person windows, original evaluation retained.')

def changed_code_digest(path):
    return 'changed-for-guard-check' if path == (ROOT/'edge/compare_teammate_cadence.py').resolve() else sha256_file(path)

with patch('dashboard.teammate_cadence_panel.sha256_file', side_effect=changed_code_digest):
    stale = AppTest.from_string('from dashboard.teammate_evaluation_panel import render_teammate_evaluation\nrender_teammate_evaluation()', default_timeout=30).run()
assert not stale.exception, stale.exception
assert any('cadence comparison is hidden' in item.value for item in stale.warning)
assert not any('Sampling' in item.value and 'Scored person windows' in item.value for item in stale.dataframe)
print('Stale-code guard passed without changing source files or the original evaluation.')
