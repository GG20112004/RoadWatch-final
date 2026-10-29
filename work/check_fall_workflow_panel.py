import json
from unittest.mock import patch
from streamlit.testing.v1 import AppTest
from shared.evaluation import ROOT
from shared.incidents import sha256_file

script='from dashboard.fall_workflow_panel import render_fall_workflow\nrender_fall_workflow()'
with patch('dashboard.fall_workflow_panel.sha256_file') as reader:
    collapsed=AppTest.from_string(script,default_timeout=30).run()
    assert not collapsed.exception,collapsed.exception
    reader.assert_not_called()
    assert not collapsed.metric
app=AppTest.from_string(script,default_timeout=40)
app.session_state['fall_workflow_expander']=True
app.run()
assert not app.exception,app.exception
assert not any('hidden' in w.value for w in app.warning),[w.value for w in app.warning]
assert [m.value for m in app.metric]==['2','2','2']
table=next(d.value for d in app.dataframe if 'Research sequence' in d.value)
assert len(table)==8
assert sorted(table['Alarm-code first trigger (s)'].dropna().tolist())==[1.301,1.501]
assert not table['Alarm before confirmation'].any()
images=[node for node in app if getattr(node,'type','') in ('imgs','images','image')]
assert len(images)==2,[(node.type) for node in app]
assert any('same detected research fall' in w.value for w in app.warning)
assert any('Physical speakers' in item.value for item in app.caption)
report=json.loads((ROOT/'storage/integration/fall-workflow/latest.json').read_text(encoding='utf-8'))
database=(ROOT/report['database']).resolve()
def changed_database(path):return 'changed-for-test' if path==database else sha256_file(path)
with patch('dashboard.fall_workflow_panel.sha256_file',side_effect=changed_database):
    stale=AppTest.from_string(script,default_timeout=40)
    stale.session_state['fall_workflow_expander']=True
    stale.run()
assert not stale.exception,stale.exception
assert any('Fall workflow results are hidden' in w.value for w in stale.warning)
assert not stale.metric and not any(getattr(node,'type','') in ('imgs','images','image') for node in stale)
print('Lazy closed panel, actual eight-row/two-evidence results and changed-database hiding pass; no files modified.')
selected=AppTest.from_string('from dashboard.evaluation_panel import render_evaluation\nrender_evaluation()',default_timeout=60)
selected.session_state['evaluation_view']='Teammate falls and fights'
selected.session_state['fall_workflow_expander']=True
selected.run()
assert not selected.exception,selected.exception
assert any(m.label=='Offline test candidates' and m.value=='2' for m in selected.metric)
assert not any('Fall workflow results are hidden' in w.value for w in selected.warning)
print('Actual selected teammate tab loads and verifies the new fall workflow.')
