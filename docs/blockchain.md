# Local blockchain evidence ledger

The project now records evidence fingerprints in a real Solidity contract on a local Hardhat Ethereum development chain. It uses funded development accounts, no real funds and no public network. The node listens only at 127.0.0.1. Evidence files, source images, camera URLs, landmarks and reviewer names are not sent to the contract.

## First run in VS Code

Open two terminals in the road-surveillance folder. In the first terminal:

```powershell
.\scripts\run_blockchain_node.ps1
```

Leave it running. In a second terminal (the + button in the terminal panel):

```powershell
.\scripts\run_blockchain_demo.ps1
```

The model assets, Node dependencies and compiled contract are already present on this machine. The demo copies a saved replay candidate into a temporary database, deploys or reuses the contract, records the evidence hash, verifies the original and verifies a changed copy. It appends bytes to the copy; the original GIF stays unchanged. This is a byte-integrity demonstration, not a visible image-editing demonstration. It also repeats the anchor and confirms no duplicate transaction is sent. The local chain is modified, while the production incident database is left unchanged. Results are saved in storage/blockchain_check.json. Run run_incident_demo.ps1 first if the replay incident database has not been created.

Expected fields:

```json
{
  "original_matches_chain": true,
  "changed_copy_matches_chain": false,
  "duplicate_transaction_prevented": true,
  "original_file_unchanged": true,
  "production_database_modified": false
}
```

## Record a real candidate from the dashboard

Restart the dashboard terminal with Ctrl+C, then run .\scripts\run_dashboard.ps1 again. Keep both the dashboard and blockchain terminals open.

1. Open Evidence ledger and click Initialize local evidence ledger. The command-line demo may already have initialized the same running chain; initialization then reuses its contract.
2. Open Incident queue and select a candidate whose evidence file exists and matches its saved hash.
3. Click Record evidence on local blockchain. Its confirmed transaction is saved in a separate SQLite receipt table. A second click reuses the same transaction within that ledger session.
4. Click Verify against current local blockchain. This reads the chain and recalculates the current file's SHA-256. A saved receipt alone never produces a verified message.

Initialization and verification happen only on explicit clicks. An old deployment address displayed in the dashboard is saved configuration, not a connection check. A receipt imported from a previous node session may still appear as a historical receipt. Errors or an unavailable chain show an unconfirmed result; they do not fall back to a green SQLite-only result. Refresh records after initialization if an already selected candidate still has its recording button disabled.

## What is recorded and checked

EvidenceLedger.sol maps SHA-256(event_id) to the evidence file's SHA-256, the registration block number and block timestamp. Only the deploying test account can write. Normal contract calls cannot overwrite an existing incident anchor. The timestamp is when the fingerprint was registered, not when an incident occurred.

The adapter checks the local Hardhat client, chain ID 31337, genesis block, deployed bytecode fingerprint and an immutable random ledger-session identifier. Verification checks the current contract mapping, emitted event, transaction receipt and current block before comparing the file's hash. A reset cannot be mistaken for the old session even when the deployment address repeats. An altered file is refused before anchoring if it no longer matches the incident's original local hash.

The contract deployment is saved at storage/ledger/deployment.json. Candidate receipts are stored in blockchain_receipts inside storage/incidents.sqlite3. They are additional records; incident payloads, acknowledgements and simulated requests are not rewritten. Evidence paths are restricted to storage/evidence. Old receipts are preserved when a candidate is recorded into a new ledger session.

## Restarting the chain

**Stopping the blockchain node resets its in-memory chain.** Restart it and initialize a new ledger session. You may record candidates again in the new session; the old receipt is retained locally but cannot verify against that new chain. Keep the node running throughout the presentation.

This is a local development demonstration controlled by this laptop's operator. It does not provide durable decentralized storage or an independently trusted audit trail. Hash verification establishes a match between bytes and a chain record; it does not prove the footage is authentic, the classifier is accurate, a crash occurred or an ambulance is needed.

## Rebuild and test

Pinned versions: Hardhat 3.18.1, ethers 6.17.0 and solc-js 0.8.37. Node 24.14.1 was used. The Solidity compiler runs locally, targeting Cancun, without downloading a separate compiler. From the project folder:

```powershell
Set-Location .\blockchain
npm ci --cache ..\.npm-cache
npm run compile
npm test
Set-Location ..
```

The six Ethereum tests start and close their own isolated local node. They test actual transactions, duplicate suppression, mismatched hashes, fabricated receipts, write restrictions and node resets. The Python suite covers receipt persistence, path restrictions, changed files, unavailable-node handling and Streamlit controls. Dashboard tests mock the RPC boundary; the command-line demo and Ethereum tests use real local transactions. Verified October 3, 2026: 42 Python tests and six Ethereum tests passed. The command-line demo confirmed the original match and changed-copy mismatch on a running local node. None of these tests measure detection accuracy.

Official references: [Hardhat local node](https://hardhat.org/docs/guides/hardhat-node), [ethers JSON-RPC provider](https://docs.ethers.org/v6/api/providers/jsonrpc/), [Solidity JavaScript compiler](https://github.com/argotorg/solc-js).
