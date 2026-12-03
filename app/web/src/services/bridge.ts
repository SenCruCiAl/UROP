// Desktop shell -> web UI bridge (contracts section 4b). In a plain browser window.surgiflow is absent and
// we return a mock that reports the desktop runtime as unavailable. `?mockBridge=sim` swaps in a clearly
// labelled simulated bridge so the install / readiness / active-session screens can be exercised in development.

export type ReadinessStatus = 'pass' | 'warn' | 'fail';
export interface ReadinessCheck {
  id: string;
  label: string;
  status: ReadinessStatus;
  detail: string;
}
export interface InstalledPackage {
  id: string;
  version: string;
  sizeBytes: number;
  installedAt: string;
}
export interface PackageProgress {
  jobId: string;
  id: string;
  version: string;
  bytesDone: number;
  bytesTotal: number;
  state: 'queued' | 'downloading' | 'verifying' | 'installed' | 'failed';
  error?: string;
}
export type RuntimeEvent =
  | { type: 'state'; phase: 'loading' | 'running' | 'paused' | 'ending'; elapsedMs: number }
  | { type: 'ended'; status: 'completed' | 'aborted'; summary: object }
  | { type: 'crashed'; hasCheckpoint: boolean }
  | { type: 'error'; code: string; message: string };

export interface DesktopSession {
  accessToken: string;
  /** ISO 8601 */
  expiresAt: string;
}

export interface SurgiFlowBridge {
  /** Hands the web login session to the desktop local services (memory only there). */
  auth: {
    setSession(s: DesktopSession): Promise<void>;
    clear(): Promise<void>;
    onAuthRequired(cb: () => void): () => void;
  };
  app: { version(): Promise<string>; checkForUpdate(): Promise<{ available: boolean; version?: string }> };
  runtime: { status(): Promise<{ installed: boolean; version?: string }> };
  readiness: { check(simulationId: string, version: string): Promise<{ checks: ReadinessCheck[] }> };
  packages: {
    list(): Promise<InstalledPackage[]>;
    install(id: string, version: string): Promise<{ jobId: string }>;
    cancel(jobId: string): Promise<void>;
    onProgress(cb: (p: PackageProgress) => void): () => void;
    /** Not yet in contracts section 4b. The UI disables "Remove" when the shell does not provide it. */
    remove?(id: string, version: string): Promise<void>;
  };
  session: {
    /** resumeFromSessionId: crash recovery. sessionId is a NEW session; the shell seeds it with that session's last checkpoint. */
    launch(a: { sessionId: string; simulationId: string; version: string; resumeFromSessionId?: string }): Promise<void>;
    pause(): Promise<void>;
    resume(): Promise<void>;
    terminate(): Promise<void>;
    onEvent(cb: (e: RuntimeEvent) => void): () => void;
  };
}

declare global {
  interface Window {
    surgiflow?: SurgiFlowBridge;
  }
}

export const BROWSER_PREVIEW_MESSAGE = 'Desktop runtime not available (browser preview)';
export type BridgeKind = 'desktop' | 'unavailable' | 'simulated';
export interface BridgeHandle {
  bridge: SurgiFlowBridge;
  kind: BridgeKind;
}

const unavailable = (): Promise<never> => Promise.reject(new Error(BROWSER_PREVIEW_MESSAGE));
const noop = () => () => undefined;
const noAuth: SurgiFlowBridge['auth'] = { setSession: () => Promise.resolve(), clear: () => Promise.resolve(), onAuthRequired: noop };

export const unavailableBridge: SurgiFlowBridge = {
  auth: noAuth,
  app: { version: () => Promise.resolve('not available (browser preview)'), checkForUpdate: unavailable },
  runtime: { status: () => Promise.resolve({ installed: false }) },
  readiness: {
    check: async () => ({
      checks: [
        { id: 'runtime', label: 'Simulation runtime', status: 'fail', detail: BROWSER_PREVIEW_MESSAGE },
        { id: 'hardware', label: 'Hardware', status: 'fail', detail: 'Hardware can only be checked by the desktop application.' },
        { id: 'assets', label: 'Simulation assets', status: 'fail', detail: 'Installed packages can only be checked by the desktop application.' },
      ],
    }),
  },
  packages: { list: () => Promise.resolve([]), install: unavailable, cancel: unavailable, onProgress: noop },
  session: { launch: unavailable, pause: unavailable, resume: unavailable, terminate: unavailable, onEvent: noop },
};

/** Development-only stand-in for the desktop shell. Never used when window.surgiflow exists. */
export function createSimulatedBridge(): SurgiFlowBridge {
  const installed = new Map<string, InstalledPackage>();
  const progressListeners = new Set<(p: PackageProgress) => void>();
  const eventListeners = new Set<(e: RuntimeEvent) => void>();
  const jobs = new Map<string, ReturnType<typeof setInterval>>();
  let jobSeq = 0;
  let ticker: ReturnType<typeof setInterval> | null = null;
  let elapsedMs = 0;
  let phase: 'loading' | 'running' | 'paused' | 'ending' = 'loading';

  const emitProgress = (p: PackageProgress) => progressListeners.forEach((cb) => cb(p));
  const emit = (e: RuntimeEvent) => eventListeners.forEach((cb) => cb(e));
  const stop = () => {
    if (ticker) clearInterval(ticker);
    ticker = null;
  };
  const crashOnce = new URLSearchParams(window.location.search).get('mockCrash') === '1';
  let crashed = false;

  return {
    auth: noAuth,
    app: {
      version: () => Promise.resolve('0.0.0-simulated'),
      checkForUpdate: () => Promise.resolve({ available: false }),
    },
    runtime: { status: () => Promise.resolve({ installed: true, version: '0.0.0-simulated' }) },
    readiness: {
      check: async (simulationId, version) => {
        await new Promise((r) => setTimeout(r, 600));
        const key = `${simulationId}@${version}`;
        return {
          checks: [
            { id: 'runtime', label: 'Simulation runtime', status: 'pass', detail: 'Simulated runtime 0.0.0-simulated is installed.' },
            { id: 'hardware', label: 'Hardware', status: 'warn', detail: 'Simulated check: GPU could not be identified; performance may vary.' },
            installed.has(key)
              ? { id: 'assets', label: 'Simulation assets', status: 'pass', detail: `Package ${key} is installed and verified.` }
              : { id: 'assets', label: 'Simulation assets', status: 'fail', detail: `Package ${key} is not installed. Install it from the simulation details page.` },
          ],
        };
      },
    },
    packages: {
      list: () => Promise.resolve([...installed.values()]),
      install: (id, version) => {
        const jobId = `job-${++jobSeq}`;
        const bytesTotal = 31 * 1024 * 1024;
        let bytesDone = 0;
        emitProgress({ jobId, id, version, bytesDone, bytesTotal, state: 'queued' });
        const timer = setInterval(() => {
          bytesDone = Math.min(bytesTotal, bytesDone + bytesTotal / 8);
          if (bytesDone < bytesTotal) {
            emitProgress({ jobId, id, version, bytesDone, bytesTotal, state: 'downloading' });
            return;
          }
          clearInterval(timer);
          jobs.delete(jobId);
          emitProgress({ jobId, id, version, bytesDone, bytesTotal, state: 'verifying' });
          setTimeout(() => {
            installed.set(`${id}@${version}`, { id, version, sizeBytes: bytesTotal, installedAt: new Date().toISOString() });
            emitProgress({ jobId, id, version, bytesDone, bytesTotal, state: 'installed' });
          }, 700);
        }, 500);
        jobs.set(jobId, timer);
        return Promise.resolve({ jobId });
      },
      cancel: (jobId) => {
        const t = jobs.get(jobId);
        if (t) clearInterval(t);
        jobs.delete(jobId);
        emitProgress({ jobId, id: '', version: '', bytesDone: 0, bytesTotal: 0, state: 'failed', error: 'Cancelled by user.' });
        return Promise.resolve();
      },
      onProgress: (cb) => {
        progressListeners.add(cb);
        return () => progressListeners.delete(cb);
      },
      remove: (id, version) => {
        installed.delete(`${id}@${version}`);
        return Promise.resolve();
      },
    },
    session: {
      launch: ({ resumeFromSessionId }) => {
        stop();
        if (!resumeFromSessionId) elapsedMs = 0;
        phase = 'loading';
        emit({ type: 'state', phase, elapsedMs });
        setTimeout(() => {
          phase = 'running';
          emit({ type: 'state', phase, elapsedMs });
          ticker = setInterval(() => {
            if (phase === 'running') elapsedMs += 1000;
            emit({ type: 'state', phase, elapsedMs });
            if (crashOnce && !crashed && elapsedMs >= 5000) {
              crashed = true;
              stop();
              emit({ type: 'crashed', hasCheckpoint: true });
            }
          }, 1000);
        }, 800);
        return Promise.resolve();
      },
      pause: () => {
        phase = 'paused';
        emit({ type: 'state', phase, elapsedMs });
        return Promise.resolve();
      },
      resume: () => {
        phase = 'running';
        emit({ type: 'state', phase, elapsedMs });
        return Promise.resolve();
      },
      terminate: () => {
        stop();
        phase = 'ending';
        emit({ type: 'state', phase, elapsedMs });
        return Promise.resolve();
      },
      onEvent: (cb) => {
        eventListeners.add(cb);
        return () => eventListeners.delete(cb);
      },
    },
  };
}

let cached: BridgeHandle | null = null;

export function getBridge(): BridgeHandle {
  if (cached) return cached;
  if (typeof window !== 'undefined' && window.surgiflow) cached = { bridge: window.surgiflow, kind: 'desktop' };
  else if (import.meta.env.DEV && typeof window !== 'undefined' && new URLSearchParams(window.location.search).get('mockBridge') === 'sim')
    cached = { bridge: createSimulatedBridge(), kind: 'simulated' };
  else cached = { bridge: unavailableBridge, kind: 'unavailable' };
  return cached;
}

/**
 * Called by the HTTP API client whenever its access token changes (login, refresh, logout).
 * expiresIn is the backend TokenOut.expiresIn (seconds). Failures are ignored: the desktop
 * services ask again through auth.onAuthRequired.
 */
export function syncDesktopSession(t: { accessToken: string; expiresIn: number } | null): void {
  const { bridge } = getBridge();
  const p = t
    ? bridge.auth.setSession({ accessToken: t.accessToken, expiresAt: new Date(Date.now() + t.expiresIn * 1000).toISOString() })
    : bridge.auth.clear();
  p.catch(() => undefined);
}
