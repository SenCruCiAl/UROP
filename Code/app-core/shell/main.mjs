// Thin Electron main process: window + security policy + IPC forwarding to src/services.mjs.
// All logic lives in src/ (plain Node) so this file is the only thing to rewrite for a Tauri shell.
import { app, BrowserWindow, ipcMain, protocol, net, session } from 'electron';
import path from 'node:path';
import fs from 'node:fs';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { createServices } from '../src/services.mjs';
import { isAppUrl, resolveAppFile } from './policy.mjs';

const here = path.dirname(fileURLToPath(import.meta.url));
// Installed app: web UI and Unity player ship as extraResources (package.json "build"); dev: the repo folders.
const WEB_ROOT = app.isPackaged ? path.join(process.resourcesPath, 'web') : path.resolve(here, '..', '..', 'frontend', 'dist');
const APP_ORIGIN = 'app://surgiflow';

const readJson = (file) => { try { return JSON.parse(fs.readFileSync(file, 'utf8')); } catch { return {}; } };

// Config: <userData>/surgiflow.config.json overrides defaults. Never contains secrets.
// The installed app falls back to config/surgiflow.defaults.json (hosted backend); dev falls back to localhost.
function loadConfig() {
  const userData = app.getPath('userData');
  const file = readJson(path.join(userData, 'surgiflow.config.json'));
  const defaults = app.isPackaged ? readJson(path.join(here, '..', 'config', 'surgiflow.defaults.json')) : {};
  const runtimeDir = app.isPackaged ? path.join(process.resourcesPath, 'runtime') : path.join(path.dirname(process.execPath), 'runtime');
  return {
    appVersion: app.getVersion(),
    dataDir: file.dataDir ?? path.join(userData, 'data'),
    apiBaseUrl: file.apiBaseUrl ?? defaults.apiBaseUrl ?? 'http://127.0.0.1:8000/api/v1',
    publicKeyFile: file.publicKeyFile, // default: env SURGIFLOW_PUBLIC_KEY_FILE, then bundled config/package-signing-public.pem
    updateChannel: file.updateChannel,
    runtimePath: file.runtimePath ?? path.join(runtimeDir, 'SurgiFlowRuntime.exe'),
    runtimeArgs: file.runtimeArgs, // dev/E2E only: e.g. node.exe + fake-runtime.mjs as the Unity stand-in
    runtimeVersion: file.runtimeVersion ?? defaults.runtimeVersion,
    settings: file.settings,
  };
}

protocol.registerSchemesAsPrivileged([{ scheme: 'app', privileges: { standard: true, secure: true, supportFetchAPI: true } }]);

if (!app.requestSingleInstanceLock()) {
  app.quit();
} else {
  let win = null;
  let services = null;

  app.on('second-instance', () => {
    if (win) { if (win.isMinimized()) win.restore(); win.focus(); }
  });

  app.whenReady().then(() => {
    const config = loadConfig();
    const apiOrigin = new URL(config.apiBaseUrl).origin;
    const csp = [
      "default-src 'self'",
      "script-src 'self'",
      "style-src 'self'",
      "img-src 'self' data: blob:",
      "font-src 'self'",
      `connect-src 'self' ${apiOrigin}`,
      "object-src 'none'",
      "base-uri 'none'",
      "frame-ancestors 'none'",
      "form-action 'none'",
    ].join('; ');

    // Serve Code/frontend/dist over app:// with a strict CSP header; refuse anything outside WEB_ROOT.
    protocol.handle('app', async (req) => {
      const target = resolveAppFile(WEB_ROOT, req.url);
      if (!target) return new Response('not found', { status: 404 });
      const res = await net.fetch(pathToFileURL(target).toString());
      const headers = new Headers(res.headers);
      headers.set('Content-Security-Policy', csp);
      headers.set('X-Content-Type-Options', 'nosniff');
      return new Response(res.body, { status: res.status, headers });
    });

    // No remote content except the backend API. (file: is only the protocol handler reading WEB_ROOT.)
    const webRootUrl = pathToFileURL(WEB_ROOT + path.sep).toString();
    session.defaultSession.webRequest.onBeforeRequest((details, cb) => {
      const u = details.url;
      const allowed = u.startsWith(`${APP_ORIGIN}/`) || u.startsWith(`${apiOrigin}/`) || u.startsWith(webRootUrl)
        || u.startsWith('devtools://') || u.startsWith('data:') || u.startsWith('blob:');
      cb({ cancel: !allowed });
    });
    session.defaultSession.setPermissionRequestHandler((_wc, _perm, cb) => cb(false));
    session.defaultSession.setPermissionCheckHandler(() => false);

    services = createServices(config);
    services.start();

    const fromApp = (e) => {
      if (!e.senderFrame || !isAppUrl(e.senderFrame.url)) throw new Error('unauthorised sender');
    };
    const handle = (channel, fn) => ipcMain.handle(channel, (e, ...args) => { fromApp(e); return fn(...args); });
    const b = services.bridge;
    handle('sf:auth.setSession', (s) => b.auth.setSession(s)); // token stays in main-process memory only
    handle('sf:auth.clear', () => b.auth.clear());
    handle('sf:app.version', () => b.app.version());
    handle('sf:app.checkForUpdate', () => b.app.checkForUpdate());
    handle('sf:runtime.status', () => b.runtime.status());
    handle('sf:readiness.check', (id, v) => b.readiness.check(id, v));
    handle('sf:packages.list', () => b.packages.list());
    handle('sf:packages.install', (id, v) => b.packages.install(id, v));
    handle('sf:packages.cancel', (jobId) => b.packages.cancel(jobId));
    handle('sf:session.launch', (a) => b.session.launch(a));
    handle('sf:session.pause', () => b.session.pause());
    handle('sf:session.resume', () => b.session.resume());
    handle('sf:session.terminate', () => b.session.terminate());

    win = new BrowserWindow({
      width: 1440, height: 900, minWidth: 1024, minHeight: 700, show: false,
      webPreferences: {
        preload: path.join(here, 'preload.cjs'),
        contextIsolation: true, nodeIntegration: false, sandbox: true, webSecurity: true,
        webviewTag: false, spellcheck: false, devTools: !app.isPackaged,
      },
    });
    win.removeMenu();
    win.webContents.setWindowOpenHandler(() => ({ action: 'deny' }));
    win.webContents.on('will-navigate', (e, url) => { if (!isAppUrl(url)) e.preventDefault(); });
    win.webContents.on('will-redirect', (e, url) => { if (!isAppUrl(url)) e.preventDefault(); });
    win.once('ready-to-show', () => win.show());

    const send = (ch, payload) => { if (win && !win.isDestroyed()) win.webContents.send(ch, payload); };
    services.events.on('progress', (p) => send('sf:packages.progress', p));
    services.events.on('session', (e) => send('sf:session.event', e));
    services.events.on('auth-required', () => send('sf:auth.required'));

    win.loadURL(`${APP_ORIGIN}/index.html`);
  });

  let quitting = false;
  app.on('before-quit', (e) => {
    if (quitting || !services) return;
    e.preventDefault();
    quitting = true;
    services.stop().finally(() => app.quit());
  });
  app.on('window-all-closed', () => app.quit());
}
