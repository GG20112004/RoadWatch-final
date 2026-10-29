import { network } from 'hardhat';

const port = Number(process.argv[2] ?? 8545);
if (!Number.isInteger(port) || port < 1024 || port > 65535) throw new Error('Invalid local port');
const server = await network.createServer({ network: 'node', override: { loggingEnabled: false } }, '127.0.0.1', port);
await server.listen();
console.log(`RoadWatch local Hardhat test blockchain: http://127.0.0.1:${port}`);
console.log('Test accounts only. State resets when this process restarts. Keep this terminal running.');
let closing = false;
async function close() { if (!closing) { closing = true; await server.close(); } }
process.on('SIGINT', close);
process.on('SIGTERM', close);
await server.afterClosed();
