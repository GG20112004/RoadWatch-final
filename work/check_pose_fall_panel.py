from unittest.mock import patch
from streamlit.testing.v1 import AppTest
from shared.evaluation import ROOT
from shared.incidents import sha256_file

script='from dashboard.teammate_evaluation_panel import render_teammate_evaluation\nrender_teammate_evaluation()'
app=AppTest.from_string(script,default_timeout=40).run()
assert not app.exception,app.exception
assert not any('hidden' in item.value for item in app.warning)
table=next(item.value for item in app.dataframe if 'Torso experiment candidate' in item.value)
assert len(table)==8
fast=table[table['Sampling']=='Every third frame — offline']
assert fast.loc[fast['Published fall reference'],'Torso experiment candidate'].all()
assert not fast.loc[~fast['Published fall reference'],'Torso experiment candidate'].any()
assert set(fast['Experimental confirmation (s)'].dropna())=={3.603,2.202}
app.radio(key='urfall_policy').set_value('script-default-stride3').run()
assert not app.exception,app.exception
print('Actual-data torso comparison passed: all eight rows, two faster-rate positives, quiet crouches and explicit offline scope.')
baseline_path=ROOT/'storage/teammate_evaluation/pose-fall-rule.json'
def changed_cache(path): return 'changed-for-test' if path==baseline_path else sha256_file(path)
with patch('dashboard.fall_rule_panel.sha256_file',side_effect=changed_cache):
    stale=AppTest.from_string(script,default_timeout=40).run()
assert not stale.exception,stale.exception
assert any('Pose-rule comparison is hidden' in item.value for item in stale.warning)
assert not any('Torso experiment candidate' in item.value for item in stale.dataframe)
print('Changed pose-cache fingerprint hides comparison; no files modified.')
