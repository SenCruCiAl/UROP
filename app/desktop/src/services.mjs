// Composes the local services into exactly the window.surgiflow bridge surface (contracts/README.md 4b).
// The Electron shell only forwards IPC to this object, so a Tauri (or any) shell can reuse it unchanged.
import { EventEmitter } from 'node:events';
import path from 'node:path';
import fs from 'node:fs/promises';
import { PackageCache, loadPublicKey } from './package-cache.mjs';
import { Downloader } from './downloader.mjs';
import { RuntimeLauncher } from './runtime-launcher.mjs';
import { SessionSync } from './session-sync.mjs';
import { checkReadiness } from './readiness.mjs';
import { checkForUpdate } from './updater.mjs';

const LOOPBACK = new Set(['127.0.0.1', '[::1]', 'localhost']);

/** The bearer token rides on every backend call, so anything but loopback must be https. */
export function assertSecureApiBaseUrl(apiBaseUrl) {
  const u = new URL(apiBaseUrl);
  if (u.protocol === 'https:' || (u.protocol === 'http:' && LOOPBACK.has(u.hostname))) return u;
  throw new Error(`apiBaseUrl must be https (plain http only for loopback): ${u.origin}`);
}

/**
 * @param {object} config
 * @param {string} config.appVersion
 * @param {string} config.dataDir           writable app data dir
 * @param {string} config.apiBaseUrl        e.g. https://host/api/v1
 * @param {string} [config.publicKeyPem]    backend package-signing Ed25519 public key (PEM)
 * @param {string} [config.publicKeyFile]   else read from this file / SURGIFLOW_PUBLIC_KEY_FILE / bundled config/
 * @param {string} config.runtimePath       Unity player exe
 * @param {string[]} [config.runtimeArgs]  extra args before -sf-ipc-port (dev: node + fake runtime stand-in)
 * @param {string} [config.runtimeVersion]
 * @param {object} [config.settings]        welcome settings
 * @param {string} [config.updateChannel] app update channel, default 'stable'
 * @param {typeof fetch} [config.fetch]   injectable for tests
 */
export function createServices(config) {
  const { appVersion, dataDir, apiBaseUrl, publicKeyPem, runtimePath, runtimeVersion, settings, fetch = globalThis.fetch } = config;
  assertSecureApiBaseUrl(apiBaseUrl);
  const events = new EventEmitter(); // 'progress', 'session', 'auth-required'

  // Login session handed over by the web UI (bridge auth.setSession). Memory only: never written to disk or logged.
  let auth = null; // { accessToken, expiresAt: ms }
  const getHeaders = () => (auth && auth.expiresAt > Date.now() ? { Authorization: `Bearer ${auth.accessToken}` } : {});
  const authFetch = async (url, init) => {
    const res = await fetch(url, { ...init, redirect: 'error' }); // pinned to the backend: never follow a redirect with the token
    if (res.status === 401) events.emit('auth-required'); // web UI refreshes and calls setSession again
    return res;
  };

  const cache = new PackageCache({ root: path.join(dataDir, 'cache'), publicKey: publicKeyPem ?? loadPublicKey(config.publicKeyFile || undefined) });
  const downloader = new Downloader({ cache, baseUrl: apiBaseUrl, getHeaders, fetch: authFetch });
  const launcher = new RuntimeLauncher({
    runtimePath, runtimeArgs: config.runtimeArgs, dataDir: path.join(dataDir, 'runtime'), settings,
    packageRoot: path.resolve(cache.root, 'packages'),
  });
  const sync = new SessionSync({ dir: path.join(dataDir, 'outbox'), baseUrl: apiBaseUrl, getHeaders, fetch: authFetch });
  let current = null; // { sessionId, crashed }

  downloader.on('progress', (p) => events.emit('progress', p));
  launcher.on('record', (r) => { sync.recordEvent(r.sessionId, r).catch(() => {}); });
  launcher.on('event', (e) => {
    if (e.type === 'crashed' && current) current.crashed = true;
    if ((e.type === 'ended' || e.type === 'crashed') && current) {
      // Upload recorded events before the UI ends the session: the backend refuses events for a completed/aborted
      // session, and the background flush (every 30 s) lost that race in the E2E run. Capped so the UI never hangs.
      // A crash ends the session as interrupted for good; "Resume" starts a new linked session (resumeFromSessionId).
      const saved = e.type === 'ended'
        ? sync.recordEnd(current.sessionId, { status: e.status, summary: e.summary })
        : sync.recordEnd(current.sessionId, { status: 'interrupted', summary: { reason: 'runtime_crash' } });
      const flushed = saved.then(() => sync.flush()).catch(() => {}); // offline: the background loop retries
      Promise.race([flushed, new Promise((r) => setTimeout(r, 5000).unref?.())]).then(() => events.emit('session', e));
      return;
    }
    events.emit('session', e);
  });

  const bridge = {
    auth: {
      setSession: async (s) => {
        const expiresAt = Date.parse(s?.expiresAt);
        if (typeof s?.accessToken !== 'string' || !s.accessToken || s.accessToken.length > 8192 || Number.isNaN(expiresAt)) {
          throw new TypeError('setSession needs {accessToken: string, expiresAt: ISO date}');
        }
        auth = { accessToken: s.accessToken, expiresAt };
      },
      clear: async () => { auth = null; },
      onAuthRequired: (cb) => { events.on('auth-required', cb); return () => events.off('auth-required', cb); },
    },
    app: {
      version: async () => appVersion,
      checkForUpdate: () => checkForUpdate({ currentVersion: appVersion, apiBaseUrl, channel: config.updateChannel, fetch }),
    },
    runtime: {
      status: async () => {
        const installed = await fs.stat(runtimePath).then((s) => s.isFile(), () => false);
        return installed && runtimeVersion ? { installed, version: runtimeVersion } : { installed };
      },
    },
    readiness: {
      check: (simulationId, version) => checkReadiness({ simulationId, version, cache, runtime: { path: runtimePath, version: runtimeVersion } }),
    },
    packages: {
      list: () => cache.list(),
      install: async (id, version) => ({ jobId: downloader.install(id, version) }),
      cancel: async (jobId) => { downloader.cancel(jobId); },
    },
    session: {
      launch: async ({ sessionId, simulationId, version, resumeFromSessionId }) => {
        const pkg = await cache.availableOffline(simulationId, version); // re-verifies hashes before every launch
        if (!pkg) throw new Error('package not installed or failed verification');
        await launcher.launch({
          sessionId, resumeFromSessionId,
          simulation: { id: simulationId, version, packageDir: pkg.dir, entry: pkg.manifest.entry },
        });
        current = { sessionId, crashed: false };
      },
      pause: async () => launcher.pause(),
      resume: async () => launcher.resume(),
      terminate: async () => {
        if (launcher.isActive) return launcher.terminate('user');
        // "End session" after a crash: already recorded as interrupted when the crash was seen.
        if (current?.crashed) current = null;
      },
    },
  };

  return {
    bridge, events, cache, downloader, launcher, sync,
    start() { sync.start(); },
    async stop() { sync.stop(); if (launcher.isActive) await launcher.terminate('shell-exit'); },
  };
}
