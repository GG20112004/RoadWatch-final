"""Local Hardhat evidence anchoring, with live RPC verification of receipts."""
from contextlib import closing
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
import threading

from shared.incidents import incident_schema, sha256_file

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_RPC = 'http://127.0.0.1:8545'
CLIENT = ROOT/'blockchain/scripts/client.mjs'
LOCK = threading.Lock()


class LedgerError(RuntimeError):
    pass


def call_node(action, **parameters):
    node = shutil.which('node')
    if not node:
        raise LedgerError('Node.js is unavailable. Install Node.js before running the local ledger.')
    try:
        process = subprocess.run([node,str(CLIENT)], input=json.dumps({'action':action,**parameters}),
            cwd=ROOT/'blockchain', text=True, encoding='utf-8', capture_output=True, timeout=30)
        # A provider may emit a diagnostic before the final protocol line.
        output = json.loads(process.stdout.strip().splitlines()[-1])
    except subprocess.TimeoutExpired:
        raise LedgerError('Local blockchain operation timed out; its result is unconfirmed.') from None
    except (OSError, ValueError, IndexError):
        raise LedgerError('Ledger dependencies or compiled contract are unavailable. See docs/blockchain.md.') from None
    if process.returncode or not output.get('ok'):
        raise LedgerError(output.get('message','Local blockchain operation failed.'))
    return output['result']


def deployment(root=ROOT):
    path = Path(root)/'storage/ledger/deployment.json'
    if not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        raise LedgerError('Local ledger configuration could not be read.') from None


def initialize_ledger(root=ROOT, rpc_url=None):
    rpc_url = rpc_url or os.environ.get('ROAD_LEDGER_RPC',DEFAULT_RPC)
    with LOCK:
        result = call_node('deploy',rpc_url=rpc_url,deployment=deployment(root))
        path = Path(root)/'storage/ledger/deployment.json'
        path.parent.mkdir(parents=True,exist_ok=True)
        temporary = path.with_suffix('.json.part')
        temporary.write_text(json.dumps(result,indent=2),encoding='utf-8')
        temporary.replace(path)
    return result


def ledger_schema(connection):
    incident_schema(connection)
    connection.execute('PRAGMA foreign_keys=ON')
    connection.execute('CREATE TABLE IF NOT EXISTS blockchain_receipts (event_id TEXT NOT NULL REFERENCES incidents(event_id), ledger_session TEXT NOT NULL, saved_at_utc TEXT NOT NULL, receipt_json TEXT NOT NULL, PRIMARY KEY(event_id,ledger_session))')


def receipts(database,event_id=None):
    if not Path(database).is_file():
        return []
    with closing(sqlite3.connect(Path(database).resolve().as_uri()+'?mode=ro',uri=True)) as connection:
        if not connection.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='blockchain_receipts'").fetchone():
            return []
        query = 'SELECT receipt_json,saved_at_utc FROM blockchain_receipts'
        parameters = ()
        if event_id is not None:
            query += ' WHERE event_id=?'
            parameters = (event_id,)
        rows = connection.execute(query+' ORDER BY saved_at_utc DESC,rowid DESC',parameters).fetchall()
    return [{**json.loads(payload),'saved_at_utc':saved} for payload,saved in rows]


def event_evidence(root,database,event_id):
    if not Path(database).is_file():
        raise LedgerError('Incident database is missing.')
    with closing(sqlite3.connect(Path(database).resolve().as_uri()+'?mode=ro',uri=True)) as connection:
        row = connection.execute('SELECT payload_json FROM incidents WHERE event_id=?',(event_id,)).fetchone()
    if not row:
        raise LedgerError('Incident does not exist.')
    event = json.loads(row[0])
    evidence = event.get('evidence',{})
    path = (Path(root)/evidence.get('path','')).resolve()
    if not path.is_relative_to((Path(root)/'storage/evidence').resolve()) or not path.is_file():
        raise LedgerError('Evidence file is missing or outside the evidence folder.')
    return path,evidence.get('sha256')


def anchor_event(database,event_id,root=ROOT):
    with LOCK:
        config = deployment(root)
        if not config:
            raise LedgerError('Initialize the local evidence ledger first.')
        path, recorded = event_evidence(root,database,event_id)
        if not isinstance(recorded,str) or not re.fullmatch(r'[a-fA-F0-9]{64}',recorded):
            raise LedgerError('A valid recorded evidence hash is required.')
        current = sha256_file(path)
        if current != recorded.lower():
            raise LedgerError('Evidence differs from its saved hash; refusing to anchor changed bytes.')
        key = hashlib.sha256(event_id.encode()).hexdigest()
        result = call_node('anchor',rpc_url=config['rpc_url'],deployment=config,incident_key=key,evidence_sha256=current)
        if result['evidence_sha256'] != current:
            raise LedgerError('The chain returned a different evidence fingerprint.')
        record = {**result,'event_id':event_id,'deployment':config}
        now = datetime.now(timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z')
        with closing(sqlite3.connect(database)) as connection,connection:
            ledger_schema(connection)
            connection.execute('INSERT OR IGNORE INTO blockchain_receipts VALUES (?,?,?,?)',
                (event_id,config['ledger_session'],now,json.dumps(record,sort_keys=True)))
    return record


def verify_file(receipt,path):
    current = sha256_file(path)
    result = call_node('verify',rpc_url=receipt['rpc_url'],deployment=receipt['deployment'],
        incident_key=receipt['incident_key'],evidence_sha256=current,transaction_hash=receipt['transaction_hash'])
    return {**result,'current_sha256':current,
        'checked_at_utc':datetime.now(timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z')}


def verify_event(database,event_id,root=ROOT):
    records = receipts(database,event_id)
    if not records:
        raise LedgerError('No local blockchain receipt is saved for this candidate.')
    path,_ = event_evidence(root,database,event_id)
    return verify_file(records[0],path)
