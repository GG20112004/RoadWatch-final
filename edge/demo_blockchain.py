"""Real local-chain anchor and tampered-copy check; no production DB writes."""
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import tempfile
import uuid

from shared.incidents import persist_events, sha256_file
from shared.ledger import ROOT, initialize_ledger, anchor_event, verify_event, verify_file, event_evidence


def main():
    database = ROOT/'storage/incidents.sqlite3'
    with closing(sqlite3.connect(database.resolve().as_uri()+'?mode=ro',uri=True)) as connection:
        rows = connection.execute('SELECT payload_json FROM incidents ORDER BY event_id').fetchall()
    candidates = [json.loads(row[0]) for row in rows]
    source = next((event for event in candidates if event.get('mode')=='offline replay' and event['incident_type']=='Suspected accident'),None)
    if source is None:
        raise RuntimeError('Run run_incident_demo.ps1 first to create a replay accident candidate.')
    config = initialize_ledger()
    with tempfile.TemporaryDirectory(prefix='road-blockchain-check-') as directory:
        temporary = Path(directory)
        test_database = temporary/'incidents.sqlite3'
        event = {**source,'event_id':'LEDGER-DEMO-' + uuid.uuid4().hex}
        persist_events(test_database,[event])
        original, recorded_hash = event_evidence(ROOT,test_database,event['event_id'])
        initial_hash = sha256_file(original)
        receipt = anchor_event(test_database,event['event_id'])
        repeated = anchor_event(test_database,event['event_id'])
        verified = verify_event(test_database,event['event_id'])
        changed = temporary/'tampered-copy.gif'
        changed.write_bytes(original.read_bytes()+b'\nChanged copy for fingerprint demonstration\n')
        mismatch = verify_file(receipt,changed)
        assert verified['matches'] and not mismatch['matches']
        assert receipt['transaction_hash']==repeated['transaction_hash'] and not repeated['created']
        assert sha256_file(original)==initial_hash==recorded_hash
        result = {'test':'Real local Hardhat blockchain anchor and changed-copy verification',
                  'chain_id':config['chain_id'],'contract_address':config['contract_address'],
                  'transaction_hash':receipt['transaction_hash'],'block_number':receipt['block_number'],
                  'original_matches_chain':verified['matches'],'changed_copy_matches_chain':mismatch['matches'],
                  'duplicate_transaction_prevented':not repeated['created'],'original_file_unchanged':True,
                  'production_database_modified':False,'public_chain_or_real_funds_used':False,
                  'limitations':'Local development chain only; restarting it resets its state. Hashes establish bytes, not incident truth, accuracy, medical need or durable decentralized storage.'}
    output = ROOT/'storage/blockchain_check.json'
    output.write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(json.dumps(result,indent=2))
    print('Results:',output.relative_to(ROOT))


if __name__=='__main__':
    main()
