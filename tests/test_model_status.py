import json
from pathlib import Path
import tempfile
import unittest

from streamlit.testing.v1 import AppTest

from shared.model_status import headline, models, status_of


class ModelStatusTests(unittest.TestCase):
    def test_status_uses_target_and_floor_on_all_three_metrics(self):
        self.assertEqual(status_of(None),'Not measured')
        self.assertEqual(status_of({'precision':.95,'recall':.91,'f1':.93}),'Meets 90% target')
        self.assertEqual(status_of({'precision':.95,'recall':.89,'f1':.92}),'Below 90% target')
        self.assertEqual(status_of({'precision':.774,'recall':.857,'f1':.814}),'Below 80% floor')

    def test_numbers_come_from_saved_reports_with_counts(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);run=root/'artifacts/models/training/video_runs/R1';run.mkdir(parents=True)
            v={'tp':5,'fp':1,'tn':3,'fn':1,'precision':5/6,'recall':5/6,'f1':5/6}
            (run/'report.json').write_text(json.dumps({'classes':['fight'],'selected_validation':{'fight':v},'selected_epoch':2}))
            t={'tp':9,'fp':0,'tn':9,'fn':1,'n':19,'precision':1.,'recall':.9,'f1':9/9.5}
            (run/'test-x.json').write_text(json.dumps({'metrics':t,'source_groups':4,'test':'x.json'}))
            (root/'storage').mkdir()
            (root/'storage/model_status_extra.json').write_text(json.dumps([{'key':'k','anomaly':'Fight','name':'n','role':'Offline candidate','current':True,'run':'R1','test':'test-x.json','note':''}]))
            rows=[r for r in models(root) if r['key']=='k']
            self.assertEqual(rows[0]['test']['n'],19);self.assertEqual(rows[0]['validation']['tp'],5)
            self.assertEqual(rows[0]['status'],'Meets 90% target')
            self.assertEqual(headline(rows)['Fight']['key'],'k')
            # a better test score on a non-current model must not change the headline (no test-based selection)
            better={**rows[0],'key':'other','current':False,'test':{**t,'f1':.99}}
            self.assertEqual(headline([better,rows[0]])['Fight']['key'],'k')

    def test_summary_renders_simple_top_and_details_on_demand(self):
        app=AppTest.from_string('''
from dashboard.summary_panel import render_summary
render_summary([{'acknowledgement':None},{'acknowledgement':'ok'}])
''',default_timeout=30).run()
        self.assertFalse(app.exception)
        self.assertTrue(any('1 alert awaiting review' in e.value for e in app.error))
        labels=[e.label for e in app.expander]
        self.assertIn('Details: 1 alert awaiting review',labels)
        self.assertIn('Details: every model with counts',labels);self.assertIn('Known limits',labels)
        self.assertTrue(any('No detector has reached the target' in c.value for c in app.caption))
        self.assertTrue(any('Below' in m.value for m in app.markdown))
        self.assertTrue(any('Other checks: not measured' in m.value for m in app.markdown))

    def test_model_with_two_frozen_tests_is_judged_by_the_weaker_one(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);run=root/'artifacts/models/training/video_runs/R2';run.mkdir(parents=True)
            (run/'report.json').write_text(json.dumps({'classes':['accident'],'selected_validation':{'accident':{'tp':1,'fp':0,'tn':1,'fn':0,'f1':1.}},'selected_epoch':1}))
            strong={'tp':9,'fp':0,'tn':9,'fn':0,'n':18,'precision':1.,'recall':1.,'f1':1.}
            weak={'tp':4,'fp':2,'tn':8,'fn':6,'n':20,'precision':4/6,'recall':.4,'f1':.5}
            (run/'test-a.json').write_text(json.dumps({'metrics':strong,'source_groups':3,'test':'a'}))
            (run/'test-b.json').write_text(json.dumps({'metrics':weak,'source_groups':5,'test':'b'}))
            (root/'storage').mkdir()
            (root/'storage/model_status_extra.json').write_text(json.dumps([{'key':'k2','anomaly':'Accident','name':'n','role':'Offline candidate','current':True,
                'run':'R2','test':'test-a.json','test_label':'Traffic','more_tests':[{'file':'test-b.json','label':'Street'}]}]))
            row=next(r for r in models(root) if r['key']=='k2')
            self.assertEqual(len(row['tests']),2)
            self.assertEqual(row['test_label'],'Street');self.assertEqual(row['test']['n'],20)
            self.assertEqual(row['status'],'Below 80% floor')


if __name__=='__main__':unittest.main()
