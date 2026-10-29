import json
from unittest.mock import patch
from streamlit.testing.v1 import AppTest
from shared.evaluation import ROOT
from shared.incidents import sha256_file

script='from dashboard.teammate_evaluation_panel import render_teammate_evaluation\nrender_teammate_evaluation()'
app=AppTest.from_string(script,default_timeout=50).run()
assert not app.exception,app.exception
assert not any('hidden' in item.value for item in app.warning),[item.value for item in app.warning]
assert any('does not establish a reliable fix' in item.value for item in app.warning)
assert any('no usable lying-reference poses' in item.value for item in app.warning)
app.radio(key='floor_control_policy').set_value('script-default-stride3').run()
assert not app.exception,app.exception
table=next(item.value for item in app.dataframe if 'Normal floor sequence' in item.value)
assert list(table['Torso rule warnings'])==[0,0]
assert list(table['With usable pose'])==[0,11]
for identifier in table['Normal floor sequence']:
    app.selectbox(key='floor_control_sequence').set_value(identifier)
    app.checkbox(key='floor_control_preview').set_value(True)
    app.run()
    assert not app.exception,app.exception
    assert app.get('video')
print('Floor panel passed both rates/two previews, zero warnings with explicit missing coverage, and clipping-dependent diagnosis.')
report=json.loads((ROOT/'storage/teammate_evaluation/floor-controls.json').read_text(encoding='utf-8'))
cache=ROOT/report['numeric_cache_path']
def changed_cache(path): return 'changed-for-test' if path==cache else sha256_file(path)
with patch('dashboard.floor_control_panel.sha256_file',side_effect=changed_cache):
    stale=AppTest.from_string(script,default_timeout=50).run()
assert not stale.exception,stale.exception
assert any('Floor-control results are hidden' in item.value for item in stale.warning)
assert not any('Normal floor sequence' in item.value for item in stale.dataframe)
print('Changed numeric cache hides stale floor results; no files modified.')
selected=AppTest.from_string('from dashboard.evaluation_panel import render_evaluation\nrender_evaluation()',default_timeout=50)
selected.session_state['evaluation_view']='Teammate falls and fights'
selected.run()
assert not selected.exception,selected.exception
assert selected.radio(key='floor_control_policy')
assert any('no usable lying-reference poses' in item.value for item in selected.warning)
print('Selecting the teammate tab loads the actual floor results and coverage warning.')
