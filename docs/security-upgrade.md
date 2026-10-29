# RoadWatch demo security note

RoadWatch is a **local, single-operator demo**, not an enterprise security system. The dashboard, account file,
SQLite databases and Hardhat node run on one laptop. A person with laptop administrator access can control or replace
the application and its local files.

## Threat model

| Threat | Control in this demo | Residual risk |
|---|---|---|
| Guessing a password | Salted PBKDF2-SHA256 password hashes; five failed attempts trigger a 30-second lockout. | A laptop administrator can replace the app or auth file; this is not a centralized account service. |
| Stolen password for an admin/operator | TOTP required for those roles; valid codes are single-use by counter. Viewer/auditor MFA is optional. | TOTP secrets are plaintext in git-ignored `storage/auth.json`; anyone who copies it can clone an authenticator. |
| Editing or removing a log row after anchoring | Each new row links to the prior hash; local verification checks row content and links. An anchored prefix is compared with the local-chain commitment. | Before anchoring, a capable local attacker can rewrite the database and recompute the whole chain. The hash chain is not a remote log store. |
| Changing evidence bytes | Local SHA-256 checks and optional evidence receipts detect byte changes. | A matching hash proves byte consistency only; it does not prove the footage is genuine, complete or correctly interpreted. |
| Node outage or local chain reset | Verification reports an unconfirmed result when the node is unavailable or its saved deployment is stale. | The demo Hardhat chain is local and resets can invalidate prior receipts; the node is not a durable public ledger. |
| Deleting the whole access-log database | The head hash can be anchored outside the local file on the chain. | A laptop administrator can delete the entire file, including its local receipt. The on-chain commitment survives, but cannot reconstruct the log. Someone retaining the anchor reference can show the database is missing. |
| Malicious or mistaken operator action | Roles separate normal viewing, review, auditing and admin actions in the UI. | There is one operator and one laptop administrator; there is no independent approver or protected admin boundary. |

## What is and is not on-chain

The contract stores hashes only for application content: the derived incident key and the evidence SHA-256 or audit-log
head SHA-256. The chain also exposes the transaction/event and block metadata needed to confirm an anchor. It does
**not** receive usernames, passwords, TOTP secrets or codes, access-log rows, evidence bytes, video, camera locations
or incident descriptions. Local receipts and the full log remain in `storage/access_log.sqlite3`.

## Practical limits and next upgrades

The local append-only triggers are not a security boundary: a laptop administrator can drop them, rewrite the chain,
or delete the file. Anchoring makes a previously committed prefix detectable if that prefix later changes, provided
the chain and its reference are still available. Legacy rows created before hash chaining remain unchained. A chain
reset or unavailable node means the result is unconfirmed, not verified.

For production, move accounts to an identity provider with enforced MFA, keep secrets in an OS-backed or managed
secret store, write audit events to a remotely controlled append-only service, and retain anchor receipts/backups
outside the operator laptop. Add independent administrative roles, key rotation and a documented recovery process.
