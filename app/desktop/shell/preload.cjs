// Exposes window.surgiflow exactly per contracts/README.md 4b. Runs sandboxed: only 'electron' is requireable.
// Nothing from Node or ipcRenderer leaks into the page; callbacks receive plain payloads only.
const { contextBridge, ipcRenderer } = require('electron');

const call = (channel) => (...args) => ipcRenderer.invoke(channel, ...args);

function subscribe(channel, cb) {
  if (typeof cb !== 'function') throw new TypeError('callback must be a function');
  const listener = (_event, payload) => cb(payload);
  ipcRenderer.on(channel, listener);
  return () => ipcRenderer.removeListener(channel, listener);
}

contextBridge.exposeInMainWorld('surgiflow', {
  auth: {
    setSession: (s) => ipcRenderer.invoke('sf:auth.setSession', { accessToken: String(s?.accessToken), expiresAt: String(s?.expiresAt) })
      .then(() => undefined),
    clear: () => ipcRenderer.invoke('sf:auth.clear').then(() => undefined),
    onAuthRequired: (cb) => { if (typeof cb !== 'function') throw new TypeError('callback must be a function'); return subscribe('sf:auth.required', () => cb()); },
  },
  app: {
    version: call('sf:app.version'),
    checkForUpdate: call('sf:app.checkForUpdate'),
  },
  runtime: {
    status: call('sf:runtime.status'),
  },
  readiness: {
    check: (simulationId, version) => ipcRenderer.invoke('sf:readiness.check', String(simulationId), String(version)),
  },
  packages: {
    list: call('sf:packages.list'),
    install: (id, version) => ipcRenderer.invoke('sf:packages.install', String(id), String(version)),
    cancel: (jobId) => ipcRenderer.invoke('sf:packages.cancel', String(jobId)).then(() => undefined),
    onProgress: (cb) => subscribe('sf:packages.progress', cb),
  },
  session: {
    launch: (a) => ipcRenderer.invoke('sf:session.launch', {
      sessionId: String(a?.sessionId), simulationId: String(a?.simulationId), version: String(a?.version),
      ...(a?.resumeFromSessionId != null && { resumeFromSessionId: String(a.resumeFromSessionId) }),
    }).then(() => undefined),
    pause: () => ipcRenderer.invoke('sf:session.pause').then(() => undefined),
    resume: () => ipcRenderer.invoke('sf:session.resume').then(() => undefined),
    terminate: () => ipcRenderer.invoke('sf:session.terminate').then(() => undefined),
    onEvent: (cb) => subscribe('sf:session.event', cb),
  },
});
