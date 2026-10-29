import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import solc from 'solc';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const input = { language: 'Solidity', sources: {
  'EvidenceLedger.sol': { content: fs.readFileSync(path.join(root, 'contracts/EvidenceLedger.sol'), 'utf8') },
}, settings: { evmVersion: 'cancun', optimizer: { enabled: true, runs: 200 },
  outputSelection: { '*': { '*': ['abi', 'evm.bytecode.object'] } } } };
const output = JSON.parse(solc.compile(JSON.stringify(input)));
const errors = (output.errors ?? []).filter(error => error.severity === 'error');
if (errors.length) throw new Error(errors.map(error => error.formattedMessage).join('\n'));
const contract = output.contracts['EvidenceLedger.sol'].EvidenceLedger;
fs.mkdirSync(path.join(root, 'build'), { recursive: true });
fs.writeFileSync(path.join(root, 'build/EvidenceLedger.json'), JSON.stringify({
  compiler: solc.version(), abi: contract.abi, bytecode: '0x' + contract.evm.bytecode.object,
}, null, 2));
console.log('EvidenceLedger compiled with ' + solc.version());
