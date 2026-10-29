import assert from 'node:assert/strict';
import crypto from 'node:crypto';
import fs from 'node:fs';
import { after, before, test } from 'node:test';
import { network } from 'hardhat';
import { Contract, JsonRpcProvider, ZeroHash } from 'ethers';
import { execute, localUrl } from '../scripts/api.mjs';

const digest = text => crypto.createHash('sha256').update(text).digest('hex');
const abi = JSON.parse(fs.readFileSync(new URL('../build/EvidenceLedger.json', import.meta.url))).abi;
let server, url, deployment;
const incidentKey = digest('ledger-test-incident');
const evidenceHash = digest('original evidence bytes');
let anchor;

before(async () => {
  server = await network.createServer({ network: 'node', override: { loggingEnabled: false } }, '127.0.0.1', 0);
  const listening = await server.listen();
  url = `http://127.0.0.1:${listening.port}`;
  deployment = await execute({ action: 'deploy', rpc_url: url });
});
after(async () => { await server.close(); });
const command = (action, extra = {}) => execute({ action, rpc_url: url, deployment,
  incident_key: incidentKey, evidence_sha256: evidenceHash, ...extra });

test('only explicit loopback test endpoints are accepted', () => {
  for (const unsafe of ['https://mainnet.example:8545', 'http://192.168.1.1:8545', 'http://localhost:8545',
    'http://user:secret@127.0.0.1:8545', 'http://127.0.0.1:8545/path', 'http://127.0.0.1']) {
    assert.throws(() => localUrl(unsafe));
  }
});
test('real anchor receipt and duplicate are consistent', async () => {
  anchor = await command('anchor');
  assert.equal(anchor.created, true);
  const repeated = await command('anchor');
  assert.equal(repeated.created, false);
  assert.equal(repeated.transaction_hash, anchor.transaction_hash);
  assert.equal(repeated.block_number, anchor.block_number);
});
test('real chain verifies original bytes and rejects a changed digest', async () => {
  assert.equal((await command('verify', { transaction_hash: anchor.transaction_hash })).matches, true);
  const changed = await command('verify', { evidence_sha256: digest('changed evidence') });
  assert.equal(changed.status, 'hash_mismatch');
  assert.equal(changed.matches, false);
  await assert.rejects(command('anchor', { evidence_sha256: digest('changed evidence') }), /different on-chain fingerprint/);
});
test('unanchored evidence and fabricated receipts cannot be verified', async () => {
  assert.equal((await command('verify', { incident_key: digest('unregistered') })).status, 'not_anchored');
  await assert.rejects(command('verify', { transaction_hash: '0x' + digest('fabricated tx') }), /do not agree/);
});
test('the contract restricts writes and rejects overwrite and zero hashes', async () => {
  const provider = new JsonRpcProvider(url);
  try {
    const other = new Contract(deployment.contract_address, abi, await provider.getSigner(1));
    await assert.rejects(other.anchor('0x' + digest('other-incident'), '0x' + evidenceHash), /Only owner/);
    const owner = other.connect(await provider.getSigner(0));
    await assert.rejects(owner.anchor('0x' + incidentKey, '0x' + evidenceHash), /Already anchored/);
    await assert.rejects(owner.anchor(ZeroHash, '0x' + evidenceHash), /Empty hash/);
  } finally { provider.destroy(); }
});
test('a real node restart invalidates old receipts even when contract address repeats', async () => {
  const original = deployment;
  const port = Number(new URL(url).port);
  await server.close();
  server = await network.createServer({ network: 'node', override: { loggingEnabled: false } }, '127.0.0.1', port);
  await server.listen();
  await assert.rejects(command('verify'), /reset or its contract changed/);
  const fresh = await execute({ action: 'deploy', rpc_url: url });
  assert.equal(fresh.contract_address, original.contract_address);
  assert.notEqual(fresh.ledger_session, original.ledger_session);
  await assert.rejects(command('verify'), /reset or its contract changed/);
});
