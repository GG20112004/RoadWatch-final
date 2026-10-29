"""Explicit local-chain actions; saved receipts never imply a current verification."""
import streamlit as st
from dashboard import auth
from shared.rbac import can
from shared.ledger import (
    DEFAULT_RPC, LedgerError, deployment, initialize_ledger,
    anchor_event, receipts, verify_event, call_node,
)


def ledger_controls(database, user):
    st.subheader('Evidence ledger')
    st.caption('Local Ethereum test chain · fingerprints only · no real funds')
    st.write('Keep the blockchain terminal running. Initialize the ledger, then open a candidate in Incident queue to record its evidence fingerprint.')
    st.code('.\\scripts\\run_blockchain_node.ps1', language='powershell')
    try:
        config = deployment()
        if config:
            st.write('Last saved deployment:', config['contract_address'])
            st.caption('This saved configuration does not confirm that the chain is currently running.')
        left, right = st.columns(2)
        if can(user.get('role'), 'init_ledger') and left.button('Initialize local evidence ledger', key='initialize_ledger'):
            if not auth.check_permission(user.get('role'), user.get('username'), 'init_ledger'):
                st.error('Your role cannot initialize the evidence ledger.')
                return
            with st.spinner('Checking the local chain and contract…'):
                result = initialize_ledger()
            st.success('Existing ledger confirmed.' if result['reused'] else 'New local ledger session initialized.')
            st.write('Contract:', result['contract_address'])
        if right.button('Check local blockchain connection', key='check_ledger'):
            with st.spinner('Connecting to the local test node…'):
                result = call_node('status', rpc_url=DEFAULT_RPC)
            st.success(f"Local test node connected · chain {result['chain_id']}")
        records = receipts(database)
        st.metric('Saved candidate receipts', len(records))
        st.caption('Receipts can belong to previous sessions. Verify a candidate to check its transaction against the current chain.')
    except (LedgerError, OSError) as error:
        st.warning(str(error))
    st.info('Stopping the node resets this test blockchain. Initialize a new session after restarting it; earlier receipts remain historical records. A fingerprint checks file integrity, not whether an accident happened.')


def evidence_ledger(database, event, current_hash, user):
    event_id = event['event_id']
    st.write('**Blockchain evidence verification**')
    st.caption('Recording and verification use the local test node. Source images and camera locations are not placed on-chain.')
    try:
        config = deployment()
        records = receipts(database, event_id)
        if records:
            latest = records[0]
            st.write('Saved transaction:')
            st.code(latest['transaction_hash'])
            st.caption(f"Block {latest['block_number']} · saved receipt at {latest['saved_at_utc']} (UTC). Saved receipts are historical records. Click Verify below for a current file-integrity check.")
        else:
            st.caption('No blockchain receipt saved for this candidate.')
        ready = bool(config and current_hash and current_hash == event['evidence'].get('sha256'))
        record, check = st.columns(2)
        if can(user.get('role'), 'anchor_evidence') and record.button(
                'Record evidence on local blockchain', key=f'anchor_{event_id}', disabled=not ready):
            if not auth.check_permission(user.get('role'), user.get('username'), 'anchor_evidence'):
                st.error('Your role cannot record evidence.')
                return
            with st.spinner('Recording the evidence fingerprint…'):
                receipt = anchor_event(database, event_id)
            st.success('Evidence transaction confirmed.' if receipt['created'] else 'Existing evidence transaction confirmed; no duplicate sent.')
            st.code(receipt['transaction_hash'])
            records = receipts(database, event_id)
        if can(user.get('role'), 'verify_evidence') and check.button(
                'Verify against current local blockchain', key=f'verify_{event_id}',
                disabled=not bool(records and current_hash)):
            if not auth.check_permission(user.get('role'), user.get('username'), 'verify_evidence'):
                st.error('Your role cannot verify evidence.')
                return
            with st.spinner('Reading the transaction and comparing current file bytes…'):
                result = verify_event(database, event_id)
            if result['matches']:
                st.success('Current evidence matches the fingerprint on the running local blockchain.')
            elif result['status'] == 'hash_mismatch':
                st.error('Evidence bytes differ from the on-chain fingerprint.')
            else:
                st.warning('This evidence is not anchored on the current chain.')
            st.caption(f"Checked at {result['checked_at_utc']} (UTC).")
        if not config:
            st.caption('Start the blockchain terminal and initialize it in the Evidence ledger tab.')
    except (LedgerError, OSError) as error:
        st.warning(f'Blockchain result is unconfirmed: {error}')
