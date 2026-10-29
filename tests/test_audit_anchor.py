"""Audit-log blockchain anchor behavior using a mocked local Hardhat client."""
import json
import os
from contextlib import closing
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from dashboard import auth
from shared.audit_anchor import anchor_log_head, verify_log_anchor
from shared.ledger import LedgerError


class AuditAnchorTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.log = self.root / 'access.sqlite3'
        self.config = {'rpc_url': 'http://127.0.0.1:8545', 'ledger_session': 'test-session',
                       'contract_address': '0xcontract'}
        self.env = patch.dict(os.environ, {'ROAD_DEMO_ACCESS_LOG': str(self.log)})
        self.env.start()
        self.addCleanup(self.env.stop)
        self.addCleanup(self.temp.cleanup)
        auth.record('login', 'auditor', True, path=self.log)
        self.head = auth.chain_head(self.log)
        self.receipt = {'evidence_sha256': self.head['head_hash'], 'incident_key': 'a' * 64,
                        'transaction_hash': '0x' + 'b' * 64, 'block_number': 4,
                        'rpc_url': self.config['rpc_url'], 'created': True}

    def anchor(self, call_node):
        with patch('shared.audit_anchor.deployment', return_value=self.config):
            return anchor_log_head(self.root)

    def test_anchor_creates_a_receipt_in_separate_table(self):
        with patch('shared.audit_anchor.call_node', return_value=self.receipt) as call_node:
            saved = self.anchor(call_node)
        self.assertEqual(saved['head_hash'], self.head['head_hash'])
        self.assertEqual(saved['row_count'], 1)
        call_node.assert_called_once()
        args = call_node.call_args.kwargs
        self.assertEqual(args['action'] if 'action' in args else call_node.call_args.args[0], 'anchor')
        with closing(sqlite3.connect(self.log)) as db, db:
            row = db.execute('SELECT row_count, head_hash, receipt_json FROM audit_anchors').fetchone()
            self.assertEqual(row[:2], (1, self.head['head_hash']))
            self.assertEqual(json.loads(row[2])['transaction_hash'], self.receipt['transaction_hash'])
            self.assertIsNone(db.execute("SELECT 1 FROM sqlite_master WHERE name='blockchain_receipts'").fetchone())

    def test_duplicate_head_reuses_saved_receipt_without_second_rpc_call(self):
        with patch('shared.audit_anchor.call_node', return_value=self.receipt) as call_node:
            first = self.anchor(call_node)
            second = self.anchor(call_node)
        self.assertEqual(second, first)
        call_node.assert_called_once()

    def test_edited_log_row_is_reported_as_tampered(self):
        with patch('shared.audit_anchor.call_node', return_value=self.receipt):
            self.anchor(None)
        with closing(sqlite3.connect(self.log)) as db, db:
            db.execute('DROP TRIGGER access_log_no_update')
            db.execute("UPDATE access_log SET username='edited' WHERE id=1")
        with patch('shared.audit_anchor.call_node', return_value={
                **self.receipt, 'status': 'verified', 'matches': True,
                'evidence_sha256': self.head['head_hash']}):
            result = verify_log_anchor()
        self.assertEqual(result['state'], 'log_tampered')

    def test_down_node_returns_chain_unavailable(self):
        with patch('shared.audit_anchor.call_node', return_value=self.receipt):
            self.anchor(None)
        with patch('shared.audit_anchor.call_node', side_effect=LedgerError('node is down')):
            result = verify_log_anchor()
        self.assertEqual(result['state'], 'chain_unavailable')


if __name__ == '__main__':
    unittest.main()
