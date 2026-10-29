"""Anchor and verify an access-log hash-chain head on the local Hardhat chain."""
from contextlib import closing
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sqlite3
import threading

from dashboard import auth
from shared.ledger import ROOT, LedgerError, call_node, deployment

_ANCHOR_LOCK = threading.Lock()


def _connect_log():
    """Ensure the access-log schema exists and return a connection with audit_anchors."""
    db = auth.connect()
    db.execute('''CREATE TABLE IF NOT EXISTS audit_anchors (
        row_count INTEGER NOT NULL,
        head_hash TEXT NOT NULL,
        saved_at_utc TEXT NOT NULL,
        receipt_json TEXT NOT NULL,
        PRIMARY KEY (row_count, head_hash))''')
    db.commit()
    return db


def _save_time():
    return datetime.now(timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')


def anchor_log_head(root=ROOT):
    """Anchor the current chained log prefix, reusing a local receipt for the same head."""
    integrity = auth.verify_chain()
    if not integrity['ok']:
        raise LedgerError(f"Access log is tampered at row id {integrity['first_bad_id']}; refusing to anchor it.")
    head = auth.chain_head()
    row_count, head_hash = head['row_count'], head['head_hash']
    if not head_hash:
        raise LedgerError('There is no chained access-log head to anchor.')
    with _ANCHOR_LOCK:
        with closing(_connect_log()) as db:
            existing = db.execute('''SELECT receipt_json FROM audit_anchors
                WHERE row_count=? AND head_hash=?''', (row_count, head_hash)).fetchone()
            if existing:
                return json.loads(existing[0])

        config = deployment(root)
        if not config:
            raise LedgerError('Initialize the local evidence ledger first.')
        incident_key = hashlib.sha256(
            f'audit-log-head:{row_count}:{head_hash}'.encode('utf-8')).hexdigest()
        result = call_node('anchor', rpc_url=config['rpc_url'], deployment=config,
                           incident_key=incident_key, evidence_sha256=head_hash)
        if result.get('evidence_sha256', '').lower().removeprefix('0x') != head_hash.lower():
            raise LedgerError('The chain returned a different audit-log fingerprint; result unconfirmed.')
        receipt = {**result, 'deployment': config, 'incident_key': incident_key,
                   'row_count': row_count, 'head_hash': head_hash}
        with closing(_connect_log()) as db, db:
            db.execute('INSERT OR IGNORE INTO audit_anchors '
                       '(row_count, head_hash, saved_at_utc, receipt_json) VALUES (?, ?, ?, ?)',
                       (row_count, head_hash, _save_time(), json.dumps(receipt, sort_keys=True)))
            saved = db.execute('SELECT receipt_json FROM audit_anchors '
                               'WHERE row_count=? AND head_hash=?', (row_count, head_hash)).fetchone()
        return json.loads(saved[0])


def _verify_prefix(row_count):
    """Recompute the first `row_count` rows, including every available hash link."""
    if row_count < 1:
        return False, None
    path = auth.log_path()
    if not Path(path).is_file():
        return False, None
    with closing(sqlite3.connect(path, timeout=30)) as db:
        rows = db.execute('''SELECT id, utc, username, event, success, section, detail, prev_hash, row_hash
            FROM access_log ORDER BY id LIMIT ?''', (row_count,)).fetchall()
    if len(rows) != row_count:
        return False, None
    previous = auth.CHAIN_GENESIS
    for row in rows:
        row_id, utc, username, event, success, section, detail, prev_hash, row_hash = row
        if prev_hash is None and row_hash is None:
            continue  # pre-chain legacy row
        expected = auth._row_digest(previous, row_id, utc, username, event, success, section, detail)
        if prev_hash != previous or row_hash != expected:
            return False, None
        previous = row_hash
    return True, previous if previous != auth.CHAIN_GENESIS else None


def verify_log_anchor():
    """Verify the latest saved audit receipt and its anchored log prefix."""
    with closing(_connect_log()) as db:
        row = db.execute('''SELECT row_count, head_hash, receipt_json FROM audit_anchors
            ORDER BY saved_at_utc DESC, rowid DESC LIMIT 1''').fetchone()
    if not row:
        return {'state': 'not_anchored'}
    row_count, saved_head, payload = row
    try:
        receipt = json.loads(payload)
        result = call_node('verify', rpc_url=receipt['rpc_url'], deployment=receipt['deployment'],
                           incident_key=receipt['incident_key'], evidence_sha256=saved_head,
                           transaction_hash=receipt['transaction_hash'])
    except Exception as error:
        return {'state': 'chain_unavailable', 'message': str(error)}
    if result.get('status') == 'not_anchored':
        return {'state': 'not_anchored'}
    if result.get('status') != 'verified' or not result.get('matches'):
        return {'state': 'log_tampered', 'row_count': row_count,
                'head_hash': saved_head, 'message': 'The chain receipt does not match the saved audit anchor.'}
    on_chain_head = result.get('evidence_sha256', '').lower().removeprefix('0x')
    try:
        intact, current_head = _verify_prefix(row_count)
    except (OSError, sqlite3.Error) as error:
        return {'state': 'log_tampered', 'row_count': row_count, 'head_hash': saved_head,
                'message': f'Could not recompute the anchored log prefix: {error}'}
    if not intact or current_head is None or current_head.lower() != on_chain_head:
        return {'state': 'log_tampered', 'row_count': row_count,
                'head_hash': saved_head, 'current_head_hash': current_head}
    return {'state': 'verified', 'row_count': row_count, 'head_hash': on_chain_head}
