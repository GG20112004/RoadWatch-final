import json
from unittest.mock import patch
from streamlit.testing.v1 import AppTest
from shared.evaluation import ROOT
from shared.incidents import sha256_file

script='from dashboard.accident_recheck_panel import render_accident_recheck\nrender_accident_recheck()'
with patch('dashboard.accident_recheck_panel.sha256_file') as read:
    closed=AppTest.from_string(script,default_timeout=25).run()
    assert not closed.exception,closed.exception
    read.assert_not_called()
app=AppTest.from_string(script,default_timeout=35)
app.session_state['accident_recheck_expander']=True
app.run()
assert not app.exception,app.exception
assert not any('hidden' in w.value for w in app.warning),[w.value for w in app.warning]
assert [m.value for m in app.metric]==['1/5','4/5','0 / 1']
table=next(d.value for d in app.dataframe if 'Video' in d.value)
assert len(table)==8
assert table.loc[table['Video']=='traffic-review-01','Alternative candidate'].iloc[0]
assert not table.loc[table['Video']=='accident-gallery-02','Alternative candidate'].iloc[0]
app.selectbox(key='accident_recheck_video').set_value('traffic-review-01')
app.checkbox(key='accident_recheck_preview').set_value(True)
app.run()
assert not app.exception,app.exception
assert app.get('video')
assert any('Unknown accident label' in c.value for c in app.caption)
report=json.loads((ROOT/'storage/evaluation/accident-recheck/latest.json').read_text(encoding='utf-8'))
source=(ROOT/'data/evaluation/traffic-review-01.mp4').resolve()
def changed_source(path):return 'changed-for-test' if path==source else sha256_file(path)
with patch('dashboard.accident_recheck_panel.sha256_file',side_effect=changed_source):
    stale=AppTest.from_string(script,default_timeout=35)
    stale.session_state['accident_recheck_expander']=True
    stale.run()
assert not stale.exception,stale.exception
assert any('Paired accident results are hidden' in w.value for w in stale.warning)
assert not stale.metric and not stale.get('video')
print('Lazy closed state, actual eight-clip counts, normal-traffic false warning, rear-end miss, video and changed-source hiding pass.')
selected=AppTest.from_string('from dashboard.evaluation_panel import render_evaluation\nrender_evaluation()',default_timeout=40)
selected.session_state['accident_recheck_expander']=True
selected.run()
assert not selected.exception,selected.exception
assert any(m.label=='Alternative: accident clips warned' and m.value=='4/5' for m in selected.metric)
assert not any('Paired accident results are hidden' in w.value for w in selected.warning)
print('Actual default accident evaluation tab loads the paired comparison.')
