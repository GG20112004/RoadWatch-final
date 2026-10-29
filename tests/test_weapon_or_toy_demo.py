"""Demo mode entry 'Possible weapon or toy' (Claude, 28 Oct 2026): recorded detector output, banner only, no siren."""
import json
from pathlib import Path
import tempfile
import unittest

from streamlit.testing.v1 import AppTest

from dashboard import weapon_or_toy_demo as toy
from dashboard.demo_player import weapon_trace_payload
from shared.incidents import sha256_file

ROOT = Path(__file__).resolve().parents[1]


class WeaponOrToyDemoTests(unittest.TestCase):
    def test_recorded_trace_matches_clip_model_and_threshold(self):
        manifest, trace, source, _ = toy.toy_record()
        self.assertEqual(sha256_file(source), manifest['sha256'])
        self.assertEqual(trace['source_sha256'], manifest['sha256'])
        self.assertAlmostEqual(trace['threshold'], 0.30)
        self.assertTrue(trace['model'].endswith('07945f8642432db2ac23e7655e745b63932a7292737e8dcec88f0c16542426bb'))
        self.assertEqual(trace['decoded_frames'], 199)
        # Every box carries the detector's own label and score; none was added by hand.
        for s in trace['samples']:
            for b in s['boxes']:
                self.assertEqual(b['kind'], 'possible weapon'); self.assertGreaterEqual(b['score'], 0.30)

    def test_no_siren_and_no_red_marker(self):
        trace = {'samples': [{'seconds': 0., 'score': 0.}, {'seconds': .1, 'score': .5}], 'decoded_frames': 3, 'fps': 25.,
                 'threshold': .3, 'candidates': [{'clock': .1}, {'clock': 2.}]}
        payload = toy.toy_payload(trace, 'u')
        self.assertEqual(len(payload['alarms']), 2)
        self.assertTrue(all(a['siren'] is False and a['marker'] is False for a in payload['alarms']))
        self.assertTrue(all(a['type'] == 'Possible weapon or toy: cannot tell, human review needed' for a in payload['alarms']))
        self.assertEqual(payload['flags'], []); self.assertTrue(payload['bannerPrefix'])  # orange experimental banner
        html = (ROOT / 'dashboard/demo_player_component/index.html').read_text(encoding='utf-8')
        self.assertIn('if(a.siren!==false)fire()', html)

    def test_banner_has_no_small_note_line(self):
        # 29 Oct 2026 display tidy-up: the small line under the banner title is gone; '' is not replaced by the default.
        payload = toy.toy_payload({'samples': [], 'decoded_frames': 1, 'fps': 25., 'threshold': .3, 'candidates': []})
        self.assertEqual(payload['bannerNote'], '')
        html = (ROOT / 'dashboard/demo_player_component/index.html').read_text(encoding='utf-8')
        self.assertIn("note=args.bannerNote??'Recorded demo detection", html)  # missing note: default kept for other clips
        self.assertIn("(kinds.length&&note?'<small>'", html)
        self.assertNotIn('No siren · recorded detector box', (ROOT / 'dashboard/weapon_or_toy_demo.py').read_text(encoding='utf-8'))

    def test_other_weapon_clip_keeps_its_siren(self):
        payload = weapon_trace_payload({'sha256': 'x', 'duration_seconds': 5, 'role': 'experimental'},
                                       {'candidates': [{'clock': 1.}], 'threshold': .3, 'samples': []})
        self.assertNotIn('siren', payload['alarms'][0])

    def test_caption_wording(self):
        self.assertEqual(toy.CAPTION, 'Possible weapon or toy: cannot tell, human review needed')
        self.assertIn('missed it', toy.observed({'samples': [{'seconds': 0., 'score': 0., 'boxes': []}], 'candidates': []}))
        _, trace, _, _ = toy.toy_record()
        self.assertTrue(toy.observed(trace).startswith('Observed:') or 'missed' in toy.observed(trace))

    def test_changed_clip_is_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); manifest = json.loads((ROOT / toy.MANIFEST).read_text(encoding='utf-8'))
            (root / toy.MANIFEST).parent.mkdir(parents=True)
            (root / toy.MANIFEST).write_text(json.dumps(manifest), encoding='utf-8')
            (root / 'DEMO_VIDEOS' / manifest['file']).write_bytes(b'not the clip')
            (root / manifest['recorded']['trace']).parent.mkdir(parents=True)
            (root / manifest['recorded']['trace']).write_text('{}', encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'fingerprint'):
                toy.toy_record(root)

    def test_demo_mode_lists_and_renders_the_entry(self):
        app = AppTest.from_string('''
import streamlit as st
from dashboard.demo_panel import render_demo_mode
from dashboard.weapon_or_toy_demo import TOY_KEY
st.session_state.setdefault('demo_pack_clip', TOY_KEY)
render_demo_mode()
''', default_timeout=60).run()
        self.assertFalse(app.exception)
        options = list(app.selectbox[0].options)
        self.assertIn(toy.TITLE, options)
        # after the street CCTV entry, followed by the staged A/B/C entries (29 Oct), the simulated test last
        self.assertEqual(options.index(toy.TITLE), len(options) - 2 - len(toy.staged_entries()))
        self.assertTrue(any('cannot tell a weapon from a toy' in w.value for w in app.warning))
        self.assertTrue(any(toy.CAPTION in m.value for m in app.markdown))
        self.assertFalse(any('siren latches' in c.value for c in app.caption))


class StagedWeaponOrToyDemoTests(unittest.TestCase):
    """Team-staged fixed-camera clips A/B/C (Claude, 29 Oct 2026)."""
    def test_three_entries_with_exact_titles(self):
        entries = toy.staged_entries()
        self.assertEqual([e['id'] for e in entries], ['A', 'B', 'C'])
        for e in entries:
            self.assertEqual(e['title'], 'Possible weapon or toy (experimental) · staged, fixed camera, own footage '
                                         f"({e['id']}), actual detector output")
            self.assertTrue(e['key'].startswith(toy.STAGED_KEY_PREFIX))
            self.assertIn('Staged by the project team, own footage', e['source']['description'])
            self.assertEqual(e['source']['license'], 'Own work, used with consent')
            self.assertIs(e['siren'], False)

    def test_copies_are_byte_identical_and_traces_are_real_detector_output(self):
        for e in toy.staged_entries():
            manifest, trace, source, _ = toy.toy_record(manifest=e)
            self.assertEqual(sha256_file(source), e['original_sha256'])  # no filter, crop, resize or timestamp
            self.assertEqual(trace['source_sha256'], e['sha256'])
            self.assertAlmostEqual(trace['threshold'], 0.30)
            self.assertTrue(trace['model'].endswith('07945f8642432db2ac23e7655e745b63932a7292737e8dcec88f0c16542426bb'))
            for s in trace['samples']:
                for b in s['boxes']:
                    self.assertEqual(b['kind'], 'possible weapon'); self.assertGreaterEqual(b['score'], 0.30)
            # every candidate is one the existing two-in-a-row rule produced on a confirmed sample
            confirmed = {s['seconds'] for s in trace['samples'] if s['confirmed']}
            self.assertTrue(all(c['clock'] in confirmed for c in trace['candidates']))

    def test_staged_payloads_have_no_siren_and_no_red_marker(self):
        for e in toy.staged_entries():
            _, trace, _, _ = toy.toy_record(manifest=e)
            payload = toy.toy_payload(trace, 'u')
            self.assertEqual(len(payload['alarms']), len(trace['candidates']))
            self.assertTrue(all(a['siren'] is False and a['marker'] is False for a in payload['alarms']))
            self.assertEqual(payload['flags'], [])

    def test_observed_text_is_computed_from_the_trace(self):
        trace = {'samples': [{'seconds': 1., 'score': .4, 'confirmed': False, 'boxes': [{'score': .4}]},
                             {'seconds': 2., 'score': .6, 'confirmed': True, 'boxes': [{'score': .6}, {'score': .31}]}],
                 'candidates': [{'clock': 2.}]}
        self.assertIn('first at 1.00 s', toy.observed(trace))
        self.assertEqual(toy.observed_detail(trace), '3 box(es) in total; last at 2.00 s; confidence 0.31–0.60; '
                                                    '1 sample(s) confirmed by the two-in-a-row rule.')
        self.assertEqual(toy.observed_detail({'samples': [{'seconds': 0., 'boxes': []}]}), '')

    def test_family_walk_entry_is_unchanged(self):
        manifest = json.loads((ROOT / toy.MANIFEST).read_text(encoding='utf-8'))
        self.assertEqual(manifest['sha256'], '89fbc9f6f4d20ed69b2408854ce2dba2e9fc27cfadcf292c397992dbaee933c8')
        self.assertNotIn(manifest['sha256'], [e['sha256'] for e in toy.staged_entries()])
        self.assertEqual(toy.TITLE, 'Possible weapon or toy (experimental) · family walk outdoors, actual detector output')

    def test_no_overlap_with_frozen_tests_or_training_records(self):
        hashes = [e['sha256'] for e in toy.staged_entries()]
        records = list((ROOT / 'data/evaluation').rglob('*.json')) + list((ROOT / 'data/training').rglob('*.json'))
        self.assertTrue(records)
        for path in records:
            text = path.read_text(encoding='utf-8', errors='ignore')
            for h in hashes:
                self.assertNotIn(h, text, path)
            self.assertNotIn('staged_fixed_camera_lane', text, path)

    def test_demo_mode_renders_each_staged_entry(self):
        for e in toy.staged_entries():
            app = AppTest.from_string(f'''
import streamlit as st
from dashboard.demo_panel import render_demo_mode
st.session_state.setdefault('demo_pack_clip', {e['key']!r})
render_demo_mode()
''', default_timeout=60).run()
            self.assertFalse(app.exception)
            options = list(app.selectbox[0].options)
            self.assertEqual(options[-1], 'SIMULATED ALARM TEST · not a detection')
            self.assertIn(e['title'], options)
            self.assertTrue(any('cannot tell a weapon from a toy' in w.value for w in app.warning))
            self.assertTrue(any(toy.CAPTION in m.value for m in app.markdown))
            self.assertTrue(any('box(es) in total' in m.value for m in app.markdown))
            self.assertTrue(any('Own work, used with consent' in c.value for c in app.caption))
            self.assertFalse(any('siren latches' in c.value for c in app.caption))


if __name__ == '__main__':
    unittest.main()
