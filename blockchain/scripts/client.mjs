import { execute, LedgerFault } from './api.mjs';

let input = '';
for await (const chunk of process.stdin) input += chunk;
try {
  const result = await execute(JSON.parse(input));
  console.log(JSON.stringify({ ok: true, result }));
} catch (error) {
  console.log(JSON.stringify({ ok: false, code: error instanceof LedgerFault ? error.code : 'node_unavailable',
    message: error instanceof LedgerFault ? error.message : 'Local blockchain unavailable. Start run_blockchain_node.ps1 and check the ledger setup.' }));
  process.exitCode = 1;
}
