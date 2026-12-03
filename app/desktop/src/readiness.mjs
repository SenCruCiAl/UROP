// Pre-launch readiness checks for the bridge readiness.check() shape: {checks: [{id,label,status,detail}]}.
// Anything we cannot actually measure is 'warn', never 'pass'.
import fs from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import { compareSemver } from './updater.mjs';

const GiB = 1024 ** 3;

/**
 * @param {object} o
 * @param {import('./package-cache.mjs').PackageCache} o.cache
 * @param {{path:string, version?:string}} o.runtime installed Unity player
 * @param {number} [o.minFreeBytes] disk headroom needed in the cache volume
 */
export async function checkReadiness({ simulationId, version, cache, runtime, minFreeBytes = 2 * GiB, minMemBytes = 8 * GiB, osInfo = os }) {
  const checks = [];
  const add = (id, label, status, detail) => checks.push({ id, label, status, detail });

  // Runtime
  let runtimeOk = false;
  try {
    runtimeOk = (await fs.stat(runtime?.path ?? '')).isFile();
  } catch { /* missing */ }
  if (!runtimeOk) add('runtime', 'Simulation runtime installed', 'fail', 'Runtime executable not found');
  else if (!runtime.version) add('runtime', 'Simulation runtime installed', 'warn', 'Installed, version unknown');
  else add('runtime', 'Simulation runtime installed', 'pass', `Version ${runtime.version}`);

  // Package
  let manifest = null;
  const v = await cache.verifyInstalled(simulationId, version).catch((err) => ({ ok: false, errors: [err.message] }));
  if (v.ok) {
    manifest = JSON.parse(await fs.readFile(path.join(cache.versionDir(simulationId, version), 'manifest.json'), 'utf8'));
    add('package', 'Simulation package installed and verified', 'pass', `${simulationId} ${version}`);
  } else {
    add('package', 'Simulation package installed and verified', 'fail', v.errors[0] === 'not installed' ? 'Not installed' : `Verification failed: ${v.errors[0]}`);
  }

  // minRuntime
  if (!manifest) add('min-runtime', 'Runtime version supports this package', 'warn', 'Package not available to check');
  else if (!runtimeOk || !runtime.version) add('min-runtime', 'Runtime version supports this package', 'warn', `Requires ${manifest.minRuntime}; runtime version unknown`);
  else if (compareSemver(runtime.version, manifest.minRuntime) < 0) add('min-runtime', 'Runtime version supports this package', 'fail', `Requires ${manifest.minRuntime}, installed ${runtime.version}`);
  else add('min-runtime', 'Runtime version supports this package', 'pass', `Requires ${manifest.minRuntime}, installed ${runtime.version}`);

  // Disk
  try {
    await fs.mkdir(cache.root, { recursive: true });
    const st = await fs.statfs(cache.root);
    const free = st.bavail * st.bsize;
    const detail = `${(free / GiB).toFixed(1)} GiB free`;
    add('disk', 'Free disk space', free >= minFreeBytes ? 'pass' : 'fail', detail);
  } catch {
    add('disk', 'Free disk space', 'warn', 'Could not measure free space');
  }

  // OS / memory / GPU
  const platform = osInfo.platform();
  const osDetail = `${osInfo.type()} ${osInfo.release()} (${osInfo.arch()})`;
  add('os', 'Operating system', platform === 'win32' && osInfo.arch() === 'x64' ? 'pass' : 'warn',
    platform === 'win32' ? osDetail : `${osDetail}: not a tested platform`);
  const mem = osInfo.totalmem();
  add('memory', 'System memory', mem >= minMemBytes ? 'pass' : 'warn', `${(mem / GiB).toFixed(1)} GiB`);
  add('gpu', 'Graphics', 'warn', 'GPU not detectable from local services; the runtime checks it at start');

  return { checks };
}
