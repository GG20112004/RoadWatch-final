"""Experimental demo clip: alarm must coincide with the first CONFIRMED recorded box (Claude, 23 Oct 2026)."""
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from dashboard.demo_player import demo_payload, weapon_trace, weapon_trace_payload
from shared.demo_catalog import ROOT, demo_catalog


class WeaponClipTraceTests(unittest.TestCase):
    def setUp(self):
        clips = demo_catalog()
        self.experimental = [c for c in clips if c['role'] == 'experimental']
        self.others = [c for c in clips if c['role'] != 'experimental']
        found = weapon_trace(self.experimental[0])
        if found is None:
            self.skipTest('no recorded weapon trace for the experimental clip')
        self.trace, self.preview = found

    def test_alarm_equals_first_confirmed_box(self):
        payload = weapon_trace_payload(self.experimental[0], self.trace, 'u')
        step = 1 / self.trace['sample_rate_per_second']
        first_box, first_confirmed = self.trace['first_box_seconds'], self.trace['first_confirmed_seconds']
        self.assertEqual(payload['alarms'][0]['t'], first_confirmed)
        self.assertLessEqual(payload['alarms'][0]['t'] - first_box, step + 1e-9)  # within one sample of the first box
        self.assertGreaterEqual(payload['alarms'][0]['t'], first_box)               # never before a box exists
        self.assertEqual(payload['flags'], [])  # old fixed flag times are not used
        self.assertIn('EXPERIMENTAL', payload['bannerPrefix'] + payload['alarms'][0]['type'])

    def test_candidates_follow_existing_rule(self):
        run, expected = 0, []
        for s in self.trace['samples']:
            run = run + 1 if s['boxes'] else 0
            self.assertEqual(s['confirmed'], run >= 2)
            if run == 2:
                expected.append(s['seconds'])
        self.assertEqual([c['clock'] for c in self.trace['candidates']], expected)
        self.assertEqual(self.trace['threshold'], 0.30)

    def test_other_clips_and_pure_payload_unchanged(self):
        for clip in self.others:
            self.assertIsNone(weapon_trace(clip))
        self.assertEqual(demo_payload(self.experimental[0], [])['alarms'], [])  # builder unchanged

    def test_changed_trace_is_refused(self):
        clip = self.experimental[0]
        with tempfile.TemporaryDirectory() as directory:
            for rel in (f"work/weapon/demo_traces/{clip['sha256']}.json",
                        f"storage/dashboard_demo_previews/{clip['sha256']}-weapon-boxes.mp4",
                        f"storage/dashboard_demo_previews/{clip['sha256']}-weapon-boxes.json"):
                (Path(directory) / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(ROOT / rel, Path(directory) / rel)
            self.assertIsNotNone(weapon_trace(clip, directory))
            path = Path(directory) / f"work/weapon/demo_traces/{clip['sha256']}.json"
            data = json.loads(path.read_text(encoding='utf-8')); data['candidates'] = []
            path.write_text(json.dumps(data), encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'differs'):
                weapon_trace(clip, directory)


if __name__ == '__main__':
    unittest.main()
