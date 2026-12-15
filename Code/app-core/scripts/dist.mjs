// npm run dist: build Code/frontend against the backend in config/surgiflow.defaults.json, then package the installer.
// The web bundle and the shell must agree on the API origin, so both come from that one file.
import { execSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const desktop = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const { apiBaseUrl } = JSON.parse(fs.readFileSync(path.join(desktop, 'config', 'surgiflow.defaults.json'), 'utf8'));
const origin = new URL(apiBaseUrl).origin; // httpApi appends /api/v1 itself
const runtime = path.resolve(desktop, '..', '..', 'Simulations', 'unity', 'SurgiFlowDST', 'Builds', 'Runtime', 'SurgiFlowRuntime.exe');
if (!fs.existsSync(runtime)) throw new Error(`Unity player missing: build it first (${runtime})`);

const run = (cmd, cwd, env = {}) => execSync(cmd, { cwd, stdio: 'inherit', env: { ...process.env, ...env } });
// Separate outDir so the local dev launcher's web/dist (pointing at localhost) is left alone.
run('npm run build -- --outDir dist-desktop --emptyOutDir', path.resolve(desktop, '..', 'frontend'), { VITE_API_BASE_URL: origin });
run('npx electron-builder --win', desktop);
