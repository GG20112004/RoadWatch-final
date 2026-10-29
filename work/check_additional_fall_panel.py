import json
from unittest.mock import patch
from streamlit.testing.v1 import AppTest
from shared.evaluation import ROOT
from shared.incidents import sha256_file

script='from dashboard.teammate_evaluation_panel import render_teammate_evaluation\nrender_teammate_evaluation()'
app=AppTest.from_string(script,default_timeout=45).run()
assert not app.exception,app.exception
assert not any('hidden' in item.value for item in app.warning),[item.value for item in app.warning]
table=next(item.value for item in app.dataframe if 'Frozen torso warning' in item.value)
assert len(table)==4
assert table.loc[table['Publisher fall reference'],'Frozen torso warning'].sum()==1
assert not table.loc[~table['Publisher fall reference'],'Frozen torso warning'].any()
assert any('fall missed by both pose rules' in item.value for item in app.warning)
app.radio(key='additional_fall_policy').set_value('script-default-stride3').run()
assert not app.exception,app.exception
table=next(item.value for item in app.dataframe if 'Frozen torso warning' in item.value)
assert table.loc[table['Sequence']=='urfd-fall-04','Confirmation (s)'].item()==1.301
assert sorted(table.loc[~table['Publisher fall reference'],'With usable pose'])==[30,33]
for identifier in table['Sequence']:
    app.selectbox(key='additional_fall_sequence').set_value(identifier)
    app.checkbox(key='additional_fall_preview').set_value(True)
    app.run()
    assert not app.exception,app.exception
    assert app.get('video')
print('Actual-data additional check passed both rates, four previews, one warned fall, visible missed fall and lying-control coverage.')
report=json.loads((ROOT/'storage/teammate_evaluation/additional-falls.json').read_text(encoding='utf-8'))
cache=ROOT/report['numeric_cache_path']
def changed_cache(path): return 'changed-for-test' if path==cache else sha256_file(path)
with patch('dashboard.additional_fall_panel.sha256_file',side_effect=changed_cache):
    stale=AppTest.from_string(script,default_timeout=45).run()
assert not stale.exception,stale.exception
assert any('Additional frozen fall results are hidden' in item.value for item in stale.warning)
assert not any('Frozen torso warning' in item.value for item in stale.dataframe)
print('Changed numeric cache hides stale additional results without modifying files.')
