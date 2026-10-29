from pathlib import Path
import tempfile
import unittest

from edge.check_fight_workflow import safe_evidence_path, verify_event
from shared.incidents import sha256_file
from shared.live_incidents import render_evidence


class FightWorkflowTests(unittest.TestCase):
    def test_palette_hash_and_changed_copy_are_checked_without_changing_original(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root/'evidence.gif'
            path.write_bytes(render_evidence([
                {'source_size':(320,180), 'time_seconds':index*.3,
                 'boxes':[{'box':[.1+index*.02,.1,.6,.8], 'kind':'Fight-model region'}]}
                for index in range(3)]))
            digest = sha256_file(path)
            event = {'event_id':'check', 'evidence':{'path':'evidence.gif', 'sha256':digest}}
            result = verify_event(root,event)
            self.assertTrue(result['tampered_copy_rejected'])
            self.assertTrue(result['palette_verified'])
            self.assertEqual(sha256_file(path),digest)
            self.assertEqual(result['gif_frames'],3)
            event['evidence']['sha256'] = 'wrong'
            with self.assertRaisesRegex(ValueError,'fingerprint'):
                verify_event(root,event)

    def test_external_path_and_blank_evidence_cannot_claim_visual_coverage(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with self.assertRaises(ValueError):
                safe_evidence_path(root,'../outside.gif')
            path = root/'empty.gif'
            path.write_bytes(render_evidence([{'source_size':(320,180),'time_seconds':0.,'boxes':[]}]))
            with self.assertRaisesRegex(ValueError,'no derived region'):
                verify_event(root,{'event_id':'empty','evidence':{'path':'empty.gif','sha256':sha256_file(path)}})
