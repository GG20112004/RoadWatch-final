import json
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from shared.evaluation import ROOT
from shared.incidents import sha256_file

script = 'from dashboard.teammate_evaluation_panel import render_teammate_evaluation\nrender_teammate_evaluation()'
app = AppTest.from_string(script,default_timeout=40).run()
assert not app.exception, app.exception
assert not any('hidden' in item.value.lower() for item in app.warning), [item.value for item in app.warning]
table = next(item.value for item in app.dataframe if 'Published fall reference' in item.value)
assert len(table)==4 and set(table['Fall decision']) == {'Unavailable'}
assert any('Unavailable decisions: 4/4' in item.value for item in app.warning)
app.radio(key='urfall_policy').set_value('script-default-stride3').run()
assert not app.exception, app.exception
table = next(item.value for item in app.dataframe if 'Published fall reference' in item.value)
assert table.loc[table['Sequence']=='urfd-adl-01','Fall decision'].item() == 'Candidate'
assert any('Daily activities with a fall warning: 1/2' in item.value for item in app.warning)
for identifier in table['Sequence']:
    app.selectbox(key='urfall_sequence').set_value(identifier)
    app.checkbox(key='urfall_preview').set_value(True)
    app.run()
    assert not app.exception, app.exception
    assert app.get('video')
print('Actual-data panel passed both rates and all four H.264 previews; misses, false warning and unavailable decisions are explicit.')

report = json.loads((ROOT/'storage/teammate_evaluation/urfall.json').read_text(encoding='utf-8'))
manifest_path = ROOT/report['manifest_path']
def changed_manifest(path):
    return 'changed-for-test' if path == manifest_path else sha256_file(path)
with patch('dashboard.urfall_panel.sha256_file',side_effect=changed_manifest):
    stale = AppTest.from_string(script,default_timeout=40).run()
assert not stale.exception, stale.exception
assert any('Publisher fall diagnostic is hidden' in item.value for item in stale.warning)
assert not any('Published fall reference' in item.value for item in stale.dataframe)
print('Changed source-manifest fingerprint hides stale fall results without modifying files.')
