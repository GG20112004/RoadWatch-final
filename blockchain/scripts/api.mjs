import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import { fileURLToPath } from 'node:url';
import { Contract, ContractFactory, FetchRequest, JsonRpcProvider, getBytes, ZeroHash } from 'ethers';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const artifact = JSON.parse(fs.readFileSync(path.join(root, 'build/EvidenceLedger.json'), 'utf8'));
export class LedgerFault extends Error {
  constructor(code, message) { super(message); this.code = code; }
}
export function localUrl(input = 'http://127.0.0.1:8545') {
  let url;
  try { url = new URL(input); } catch { throw new LedgerFault('invalid_rpc', 'Invalid local blockchain URL.'); }
  if (url.protocol !== 'http:' || url.hostname !== '127.0.0.1' || url.username || url.password ||
      url.search || url.hash || url.pathname !== '/' || Number(url.port) < 1024 || Number(url.port) > 65535) {
    throw new LedgerFault('invalid_rpc', 'Only an explicit local loopback test-node port is permitted.');
  }
  return url.href;
}
function bytes32(input) {
  if (typeof input !== 'string' || !/^(0x)?[a-fA-F0-9]{64}$/.test(input))
    throw new LedgerFault('invalid_hash', 'Expected a 32-byte hexadecimal hash.');
  return '0x' + input.replace(/^0x/, '').toLowerCase();
}
function codeHash(code) { return crypto.createHash('sha256').update(getBytes(code)).digest('hex'); }

async function checkedContract(provider, deployment) {
  if (!deployment || deployment.chain_id !== 31337)
    throw new LedgerFault('no_deployment', 'Initialize the local evidence ledger first.');
  const genesis = await provider.getBlock(0);
  const code = await provider.getCode(deployment.contract_address);
  if (genesis.hash !== deployment.genesis_hash || code === '0x' || codeHash(code) !== deployment.contract_code_sha256)
    throw new LedgerFault('stale_deployment', 'This local chain was reset or its contract changed. Initialize a new ledger session.');
  const contract = new Contract(deployment.contract_address, artifact.abi, provider);
  if (await contract.ledgerSession() !== deployment.ledger_session)
    throw new LedgerFault('stale_deployment', 'The local ledger session no longer matches.');
  return contract;
}

async function chainRecord(provider, contract, key, expectedTx) {
  const anchor = await contract.anchors(key);
  if (anchor.evidenceHash === ZeroHash) return null;
  const blockNumber = Number(anchor.blockNumber);
  const events = await contract.queryFilter(contract.filters.EvidenceAnchored(key), blockNumber, blockNumber);
  if (events.length !== 1 || events[0].args.evidenceHash !== anchor.evidenceHash ||
      expectedTx && events[0].transactionHash.toLowerCase() !== expectedTx.toLowerCase())
    throw new LedgerFault('invalid_receipt', 'The anchor and its transaction event do not agree.');
  const receipt = await provider.getTransactionReceipt(events[0].transactionHash);
  const block = await provider.getBlock(blockNumber);
  if (!receipt || receipt.status !== 1 || receipt.to.toLowerCase() !== (await contract.getAddress()).toLowerCase() ||
      receipt.blockHash !== block.hash || receipt.blockNumber !== blockNumber || Number(anchor.anchoredAt) !== block.timestamp)
    throw new LedgerFault('invalid_receipt', 'The current chain does not confirm the recorded transaction.');
  return { evidence_sha256: anchor.evidenceHash.slice(2), transaction_hash: receipt.hash,
    block_number: blockNumber, block_hash: block.hash, block_timestamp: block.timestamp };
}

export async function execute(data) {
  const rpcUrl = localUrl(data.rpc_url);
  const request = new FetchRequest(rpcUrl);
  request.timeout = 4000;
  const provider = new JsonRpcProvider(request, undefined, { batchMaxCount: 1, cacheTimeout: -1 });
  try {
    const chainId = Number(BigInt(await provider.send('eth_chainId', [])));
    const client = await provider.send('web3_clientVersion', []);
    if (chainId !== 31337 || !client.startsWith('HardhatNetwork/'))
      throw new LedgerFault('wrong_network', 'Only a local Hardhat chain with ID 31337 is permitted.');
    if (data.action === 'status') return { available: true, chain_id: chainId, rpc_url: rpcUrl, client };
    if (data.action === 'deploy') {
      if (data.deployment) {
        try { await checkedContract(provider, data.deployment); return { ...data.deployment, reused: true }; }
        catch (error) { if (!(error instanceof LedgerFault)) throw error; }
      }
      const signer = await provider.getSigner(0);
      const session = '0x' + crypto.randomBytes(32).toString('hex');
      const contract = await new ContractFactory(artifact.abi, artifact.bytecode, signer).deploy(session);
      const receipt = await contract.deploymentTransaction().wait(1, 10000);
      if (!receipt || receipt.status !== 1) throw new LedgerFault('deployment_failed', 'Contract deployment was not confirmed.');
      const address = await contract.getAddress();
      return { chain_id: chainId, rpc_url: rpcUrl, contract_address: address, ledger_session: session,
        genesis_hash: (await provider.getBlock(0)).hash, contract_code_sha256: codeHash(await provider.getCode(address)),
        deployment_transaction_hash: receipt.hash, owner: await signer.getAddress(),
        compiler: artifact.compiler, reused: false, mode: 'local Hardhat test chain' };
    }
    const contract = await checkedContract(provider, data.deployment);
    const key = bytes32(data.incident_key);
    const hash = bytes32(data.evidence_sha256);
    if (data.action === 'anchor') {
      const existing = await chainRecord(provider, contract, key);
      if (existing && existing.evidence_sha256 !== hash.slice(2))
        throw new LedgerFault('conflicting_anchor', 'This incident already has a different on-chain fingerprint.');
      let created = false;
      if (!existing) {
        const signer = await provider.getSigner(0);
        if ((await contract.owner()).toLowerCase() !== (await signer.getAddress()).toLowerCase())
          throw new LedgerFault('wrong_owner', 'The local test account does not own this ledger.');
        const tx = await contract.connect(signer).anchor(key, hash);
        const receipt = await tx.wait(1, 10000);
        if (!receipt || receipt.status !== 1) throw new LedgerFault('anchor_failed', 'Evidence transaction was not confirmed.');
        created = true;
      }
      return { ...(await chainRecord(provider, contract, key)), created,
        incident_key: key, ledger_session: data.deployment.ledger_session,
        contract_address: data.deployment.contract_address, chain_id: chainId,
        genesis_hash: data.deployment.genesis_hash, rpc_url: rpcUrl, mode: 'local Hardhat test chain' };
    }
    if (data.action === 'verify') {
      const record = await chainRecord(provider, contract, key, data.transaction_hash);
      if (!record) return { status: 'not_anchored', matches: false };
      const matches = record.evidence_sha256 === hash.slice(2);
      return { ...record, matches, status: matches ? 'verified' : 'hash_mismatch' };
    }
    throw new LedgerFault('invalid_action', 'Unknown ledger action.');
  } finally { provider.destroy(); }
}
