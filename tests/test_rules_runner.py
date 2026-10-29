"""Saved-demo trust boundaries and UI contract; no model inference or test scoring."""
from pathlib import Path
import hashlib
import json
import tempfile
import unittest

from edge.rules_runner import playback_alerts, read_case, run_case
from edge.rules_status import demo_rule_status


class DemoReplayTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name).resolve()
        for directory in ('DEMO_VIDEOS','work/demo_rules','edge'):(self.root/directory).mkdir(parents=True,exist_ok=True)
        self.source=self.root/'DEMO_VIDEOS/incident.mp4'
        self.source.write_bytes(b'unit fixture, not a playable video')
        self.digest=hashlib.sha256(self.source.read_bytes()).hexdigest()
        self.trace=self.root/'work/demo_rules/trace.json'
        self.result=dict(sha256=self.digest,alarm_seconds=[2.],samples=[dict(seconds=1.,alarm=False),dict(seconds=2.,alarm=True)])
        self.case=dict(id='fall-incident',kind='fall',role='incident',file='incident.mp4',sha256=self.digest,
                       trace='work/demo_rules/trace.json',expected_alarm_seconds=[2.],status='rule-based, demo-tuned, not measured')
        code=self.root/'edge/rules_demo.py';code.write_text('# fixture')
        self.manifest=dict(rule_source_sha256=hashlib.sha256(code.read_bytes()).hexdigest(),clips=[self.case],statuses=[
            dict(kind='fall',status=self.case['status'],demo_pair_passed=True,incident_alarm_seconds=[2.],normal_alarm_seconds=[],notes='Not measured'),
            dict(kind='mugging',status=self.case['status'],demo_pair_passed=False,incident_alarm_seconds=[],normal_alarm_seconds=[],notes='Missed target')])
        self.save()

    def save(self):
        self.trace.write_text(json.dumps(self.result))
        self.case['trace_sha256']=hashlib.sha256(self.trace.read_bytes()).hexdigest()
        (self.root/'DEMO_VIDEOS/RULES_DEMOS.json').write_text(json.dumps(self.manifest))

    def test_recorded_alarm_uses_player_clock_and_stable_ids(self):
        self.assertEqual(playback_alerts('fall-incident',1.99,root=self.root),[])
        first=playback_alerts('fall-incident',2.,root=self.root)
        self.assertEqual(first,playback_alerts('fall-incident',3.,root=self.root))
        self.assertTrue(first[0]['recorded_demo'])
        self.assertIn('recorded demo',first[0]['label'])
        self.assertEqual(first[0]['seconds'],2.)
        result=run_case('fall-incident',root=self.root)
        self.assertTrue(result['read_only_replay'])
        self.assertFalse(result['training_or_frozen_test_scoring'])
        for bad in (-1,float('nan'),float('inf')):
            with self.assertRaises(ValueError):playback_alerts('fall-incident',bad,root=self.root)

    def test_unqualified_cases_and_changed_inputs_are_rejected(self):
        with self.assertRaises(ValueError):read_case('mugging-incident',self.root)
        self.source.write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError,'source'):read_case('fall-incident',self.root)

    def test_trace_code_and_source_binding_are_checked(self):
        self.trace.write_text('{}')
        with self.assertRaisesRegex(ValueError,'trace'):read_case('fall-incident',self.root)
        self.save();self.result['sha256']='different';self.save()
        with self.assertRaisesRegex(ValueError,'different source'):read_case('fall-incident',self.root)
        self.result['sha256']=self.digest;self.save()
        (self.root/'edge/rules_demo.py').write_text('# changed code')
        with self.assertRaisesRegex(ValueError,'implementation'):read_case('fall-incident',self.root)

    def test_manifest_times_cannot_replace_detector_outcomes(self):
        self.case['expected_alarm_seconds']=[.5];self.save()
        with self.assertRaisesRegex(ValueError,'disagree'):read_case('fall-incident',self.root)
        self.case['expected_alarm_seconds']=[2.];self.case['role']='normal';self.save()
        with self.assertRaisesRegex(ValueError,'quiet'):read_case('fall-incident',self.root)
        self.case['role']='incident';self.case['expected_alarm_seconds']=[]
        self.result.update(alarm_seconds=[],samples=[dict(seconds=2.,alarm=False)]);self.save()
        with self.assertRaisesRegex(ValueError,'qualify'):read_case('fall-incident',self.root)

    def test_paths_cannot_escape_pack_or_trace_directory(self):
        self.case['file']='../outside.mp4';self.save()
        with self.assertRaisesRegex(ValueError,'source'):read_case('fall-incident',self.root)
        self.case['file']='incident.mp4';self.case['trace']='DEMO_VIDEOS/incident.mp4';self.save()
        with self.assertRaisesRegex(ValueError,'trace'):read_case('fall-incident',self.root)

    def test_status_table_keeps_failure_and_unmeasured_labels(self):
        rows=demo_rule_status(self.root)
        self.assertEqual(len(rows),2)
        self.assertIn('FAILED',rows[1]['Demo pair'])
        self.assertTrue(all('Not measured' in r['Accuracy / precision / recall / F1'] for r in rows))
        self.assertEqual(demo_rule_status(self.root/'missing'),[])


if __name__=='__main__':unittest.main()
