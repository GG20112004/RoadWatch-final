import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from shared.incidents import persist_events, sha256_file
from shared.ledger import LedgerError, anchor_event, receipts, verify_event


class LedgerTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.database = self.root/'storage/incidents.sqlite3'
        self.path = self.root/'storage/evidence/sample.gif'
        self.path.parent.mkdir(parents=True)
        self.path.write_bytes(b'original evidence bytes')
        self.hash = sha256_file(self.path)
        self.event = {'event_id':'ledger-test','evidence':{'path':'storage/evidence/sample.gif','sha256':self.hash}}
        persist_events(self.database,[self.event])
        self.config = {'chain_id':31337,'rpc_url':'http://127.0.0.1:8545/','ledger_session':'test-session'}
        config_path = self.root/'storage/ledger/deployment.json'
        config_path.parent.mkdir()
        config_path.write_text(json.dumps(self.config),encoding='utf-8')
        self.result = {'evidence_sha256':self.hash,'transaction_hash':'test-transaction','ledger_session':'test-session',
                       'incident_key':hashlib.sha256(b'ledger-test').hexdigest(),'rpc_url':self.config['rpc_url'],'created':True}

    def test_receipt_is_saved_once_and_original_metadata_preserved(self):
        with patch('shared.ledger.call_node',return_value=self.result):
            anchor_event(self.database,'ledger-test',self.root)
        original = receipts(self.database,'ledger-test')[0]
        with patch('shared.ledger.call_node',return_value={**self.result,'created':False}):
            anchor_event(self.database,'ledger-test',self.root)
        self.assertEqual(receipts(self.database,'ledger-test'),[original])

    def test_changed_evidence_is_not_anchored(self):
        self.path.write_bytes(b'changed before anchoring')
        with patch('shared.ledger.call_node') as rpc:
            with self.assertRaisesRegex(LedgerError,'refusing to anchor'):
                anchor_event(self.database,'ledger-test',self.root)
            rpc.assert_not_called()
        self.assertEqual(receipts(self.database),[])

    def test_new_ledger_session_preserves_the_old_receipt(self):
        with patch('shared.ledger.call_node',return_value=self.result):
            anchor_event(self.database,'ledger-test',self.root)
        config = {**self.config,'ledger_session':'new-session'}
        (self.root/'storage/ledger/deployment.json').write_text(json.dumps(config),encoding='utf-8')
        result = {**self.result,'ledger_session':'new-session','transaction_hash':'new-transaction'}
        with patch('shared.ledger.call_node',return_value=result):
            anchor_event(self.database,'ledger-test',self.root)
        self.assertEqual({record['transaction_hash'] for record in receipts(self.database)}, {'test-transaction','new-transaction'})

    def test_evidence_outside_root_is_not_read_or_anchored(self):
        event = {'event_id':'bad-path','evidence':{'path':'../outside.gif','sha256':self.hash}}
        persist_events(self.database,[event])
        with patch('shared.ledger.call_node') as rpc:
            with self.assertRaisesRegex(LedgerError,'outside the evidence folder'):
                anchor_event(self.database,'bad-path',self.root)
            rpc.assert_not_called()

    def test_verification_reads_current_bytes_and_uses_saved_receipt(self):
        with patch('shared.ledger.call_node',return_value=self.result):
            anchor_event(self.database,'ledger-test',self.root)
        self.path.write_bytes(b'changed after anchoring')
        with patch('shared.ledger.call_node',return_value={'status':'hash_mismatch','matches':False}) as rpc:
            result = verify_event(self.database,'ledger-test',self.root)
        self.assertFalse(result['matches'])
        self.assertEqual(rpc.call_args.kwargs['evidence_sha256'],sha256_file(self.path))
        self.assertEqual(rpc.call_args.kwargs['transaction_hash'],'test-transaction')

    def test_unavailable_chain_does_not_fall_back_to_sqlite_verification(self):
        with patch('shared.ledger.call_node',return_value=self.result):
            anchor_event(self.database,'ledger-test',self.root)
        with patch('shared.ledger.call_node',side_effect=LedgerError('Local blockchain unavailable')):
            with self.assertRaisesRegex(LedgerError,'unavailable'):
                verify_event(self.database,'ledger-test',self.root)
