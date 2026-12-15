// End-to-end run of the real Electron shell + built web UI + Docker backend, driven over the Chrome DevTools Protocol.
// Dependency-free (Node 22+: global WebSocket + fetch). Usage (repo root):  node Code/tools/e2e/run-e2e.mjs
// The simulation "runtime" is Code/app-core/test/fixtures/fake-runtime.mjs, a protocol-1 STAND-IN for the Unity player.
// Exit code 0 only if every assertion passes. Screenshots: Project Info/images/e2e/NN-step.png. Summary: Code/tools/e2e/.work/last-run.json
import { spawn } from 'node:child_process';
import crypto from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..', '..');
const DESKTOP = path.join(ROOT, 'Code', 'app-core');
const SHOTS = path.join(ROOT, 'Project Info', 'images', 'e2e');
// JSON text that is also safe inside evaluated page code (escapes <, > and the JS line separators).
const jsLiteral = (v) => JSON.stringify(v).replace(/[<>\u2028\u2029]/g, (c) => `\\u${c.charCodeAt(0).toString(16).padStart(4, '0')}`);
const WORK = path.join(ROOT, 'Code', 'tools', 'e2e', '.work');
const PKG = { id: 'e2e.pipeline-test', version: '0.1.0', title: 'Pipeline test asset (placeholder)' };
const CDP_PORT = Number(process.env.E2E_CDP_PORT ?? 9333);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

const template = JSON.parse(fs.readFileSync(path.join(DESKTOP, 'surgiflow.config.e2e.json'), 'utf8'));
const API = process.env.E2E_API_BASE_URL ?? template.apiBaseUrl;
const env = Object.fromEntries(fs.readFileSync(path.join(ROOT, 'Code', 'backend', '.env'), 'utf8').split(/\r?\n/)
  .filter((l) => l.includes('=') && !l.trimStart().startsWith('#')).map((l) => [l.slice(0, l.indexOf('=')).trim(), l.slice(l.indexOf('=') + 1).trim()]));
const TRAINEE = { email: env.SF_SEED_TRAINEE_EMAIL, password: env.SF_SEED_TRAINEE_PASSWORD }; // never printed

const results = [];
let shot = 0;
function check(name, ok, detail = '') {
  results.push({ name, ok: !!ok, detail });
  console.log(`${ok ? 'PASS' : 'FAIL'} ${name}${detail ? ` - ${detail}` : ''}`);
  if (!ok) throw new Error(`assertion failed: ${name}`);
}

// ---------------------------------------------------------------- CDP client
async function cdpConnect(wsUrl) {
  const ws = new WebSocket(wsUrl);
  await new Promise((res, rej) => { ws.onopen = res; ws.onerror = () => rej(new Error('CDP websocket failed')); });
  let id = 0;
  const pending = new Map();
  ws.onmessage = (m) => {
    const msg = JSON.parse(m.data);
    if (msg.id && pending.has(msg.id)) {
      const { res, rej } = pending.get(msg.id);
      pending.delete(msg.id);
      msg.error ? rej(new Error(msg.error.message)) : res(msg.result);
    }
  };
  ws.onclose = () => { for (const { rej } of pending.values()) rej(new Error('CDP connection closed (shell exited?)')); pending.clear(); };
  const send = (method, params = {}) => new Promise((res, rej) => {
    if (ws.readyState !== WebSocket.OPEN) return rej(new Error('CDP connection closed (shell exited?)'));
    const i = ++id;
    pending.set(i, { res, rej });
    ws.send(JSON.stringify({ id: i, method, params }));
  });
  return { send, close: () => ws.close() };
}

function page(cdp) {
  const evaluate = async (expr) => {
    const r = await cdp.send('Runtime.evaluate', { expression: expr, awaitPromise: true, returnByValue: true });
    if (r.exceptionDetails) throw new Error(`page error: ${r.exceptionDetails.exception?.description ?? r.exceptionDetails.text}`);
    return r.result.value;
  };
  const waitFor = async (expr, label, timeoutMs = 20_000) => {
    const end = Date.now() + timeoutMs;
    for (;;) {
      const v = await evaluate(expr).catch(() => undefined);
      if (v) return v;
      if (Date.now() > end) throw new Error(`timeout waiting for: ${label}`);
      await sleep(150);
    }
  };
  const text = () => evaluate('document.body.innerText');
  const screenshot = async (name) => {
    await sleep(250); // let the last render settle
    const { data } = await cdp.send('Page.captureScreenshot', { format: 'png' });
    const file = path.join(SHOTS, `${String(++shot).padStart(2, '0')}-${name}.png`);
    fs.writeFileSync(file, Buffer.from(data, 'base64'));
    console.log(`  screenshot ${path.relative(ROOT, file)}`);
  };
  // Click the first enabled button/link whose visible text is exactly `label` (last match if `last`).
  const click = (label, { last = false, timeoutMs } = {}) => waitFor(`(() => {
      const els = [...document.querySelectorAll('button, a')].filter((e) => e.innerText.trim() === ${jsLiteral(label)} && !e.disabled);
      const el = ${last ? 'els.at(-1)' : 'els[0]'};
      if (!el) return false; el.click(); return true; })()`, `click "${label}"`, timeoutMs);
  const type = async (labelText, value) => {
    await waitFor(`(() => { const l = [...document.querySelectorAll('label')].find((l) => l.textContent.trim().startsWith(${jsLiteral(labelText)}));
      const c = l && (l.control ?? document.getElementById(l.htmlFor)); if (!c) return false; c.focus(); c.select?.(); return true; })()`, `field ${labelText}`);
    await cdp.send('Input.insertText', { text: value }); // real input events, so React state updates
  };
  const pathname = () => evaluate('location.pathname');
  return { evaluate, waitFor, text, screenshot, click, type, pathname };
}

// ---------------------------------------------------------------- shell lifecycle
function electronExe() {
  return path.join(DESKTOP, 'node_modules', 'electron', 'dist', fs.readFileSync(path.join(DESKTOP, 'node_modules', 'electron', 'path.txt'), 'utf8').trim());
}

function writeConfig(userData, mode) {
  const cfg = { ...template, runtimePath: process.execPath, runtimeArgs: template.runtimeArgs.map((a) => (a === '${MODE}' ? mode : path.resolve(DESKTOP, a))) };
  delete cfg._comment;
  fs.mkdirSync(userData, { recursive: true });
  fs.writeFileSync(path.join(userData, 'surgiflow.config.json'), JSON.stringify(cfg, null, 2));
}

async function launchShell(mode) {
  const userData = path.join(WORK, `userdata-${mode}-${Date.now()}`); // fresh cache + outbox per scenario
  writeConfig(userData, mode);
  const child = spawn(electronExe(), [`--remote-debugging-port=${CDP_PORT}`, `--user-data-dir=${userData}`, 'shell/main.mjs'],
    { cwd: DESKTOP, stdio: ['ignore', 'pipe', 'pipe'], env: { ...process.env, ELECTRON_ENABLE_LOGGING: '0' } });
  const log = [];
  child.stdout.on('data', (d) => log.push(String(d)));
  child.stderr.on('data', (d) => log.push(String(d)));
  let target;
  const end = Date.now() + 30_000;
  while (!target) {
    if (Date.now() > end) throw new Error(`shell did not expose a page over CDP; output:\n${log.join('').slice(-2000)}`);
    try {
      const list = await (await fetch(`http://127.0.0.1:${CDP_PORT}/json/list`)).json();
      target = list.find((t) => t.type === 'page' && t.url.startsWith('app://surgiflow'));
    } catch { /* not up yet */ }
    if (!target) await sleep(300);
  }
  const cdp = await cdpConnect(target.webSocketDebuggerUrl);
  await cdp.send('Page.enable');
  await cdp.send('Runtime.enable');
  const close = async () => {
    try {
      const { webSocketDebuggerUrl } = await (await fetch(`http://127.0.0.1:${CDP_PORT}/json/version`)).json();
      const b = await cdpConnect(webSocketDebuggerUrl);
      await b.send('Browser.close').catch(() => {});
    } catch { /* already gone */ }
    cdp.close();
    const exited = new Promise((r) => child.once('exit', r));
    if (await Promise.race([exited.then(() => true), sleep(10_000).then(() => false)]) === false) child.kill();
  };
  return { cdp, p: page(cdp), close, userData, log };
}

// ---------------------------------------------------------------- shared steps
async function loginInstallPrepare(p, tag) {
  await p.waitFor(`!!document.querySelector('form[aria-label="Sign in"]')`, 'login form');
  check(`${tag}: shell loaded app://surgiflow with window.surgiflow bridge`, await p.evaluate(`location.protocol === 'app:' && typeof window.surgiflow === 'object'`));
  await p.screenshot(`${tag}-login`);
  await p.type('Email', TRAINEE.email);
  await p.type('Password', TRAINEE.password);
  await p.click('Sign in');
  await p.waitFor(`location.pathname !== '/login' && !document.querySelector('form[aria-label="Sign in"]')`, 'leave login');
  check(`${tag}: trainee logged in via the UI`, true, `landed on ${await p.pathname()}`);
  await p.screenshot(`${tag}-signed-in`);

  await p.waitFor(`(() => { const a = [...document.querySelectorAll('a')].find((a) => a.getAttribute('href') === '/library'); if (!a) return false; a.click(); return true; })()`, 'library nav');
  await p.waitFor(`document.body.innerText.includes(${JSON.stringify(PKG.title)})`, 'placeholder package in library');
  check(`${tag}: library lists the placeholder package`, true);
  await p.screenshot(`${tag}-library`);

  await p.click(PKG.title);
  await p.waitFor(`location.pathname === '/library/${PKG.id}'`, 'details page');
  await p.waitFor(`(() => { const t = [...document.querySelectorAll('[role="tab"]')].find((e) => e.innerText.trim() === 'Required assets'); if (!t) return false; t.click(); return true; })()`, 'Required assets tab');
  check(`${tag}: package files listed from the signed manifest`, await p.waitFor(`document.body.innerText.includes('pipeline-test.glb')`, 'asset list'));
  await p.waitFor(`document.body.innerText.includes('Install version ${PKG.version}') || document.body.innerText.includes('Installed: ${PKG.id}')`, 'installer state');
  await p.screenshot(`${tag}-details`);

  await p.evaluate(`window.__e2eProgress = []; window.surgiflow.packages.onProgress((x) => window.__e2eProgress.push(x.state)); true`);
  await p.click(`Install version ${PKG.version}`);
  await p.waitFor(`document.body.innerText.includes('Installed: ${PKG.id} ${PKG.version}') || (window.__e2eProgress || []).includes('failed')`, 'install finished', 60_000);
  const states = await p.evaluate('window.__e2eProgress');
  check(`${tag}: package installed with progress events`, states.at(-1) === 'installed' && !states.includes('failed'), `states: ${[...new Set(states)].join(' > ')}`);
  await p.screenshot(`${tag}-installed`);

  await p.click('Start simulation');
  await p.waitFor(`location.pathname === '/library/${PKG.id}/prepare'`, 'prepare page');
  await p.waitFor(`[...document.querySelectorAll('button')].some((b) => b.innerText.trim() === 'Start session' && !b.disabled)`, 'readiness passed, Start enabled', 30_000);
  const checks = (await p.evaluate(`window.surgiflow.readiness.check('${PKG.id}', '${PKG.version}')`)).checks;
  check(`${tag}: readiness checks have no failures`, checks.length > 0 && !checks.some((c) => c.status === 'fail'),
    checks.map((c) => `${c.id}=${c.status}`).join(', '));
  check(`${tag}: readiness labels the fake runtime stand-in`, checks.some((c) => c.id === 'runtime' && c.detail.includes('fake-runtime')));
  await p.screenshot(`${tag}-readiness`);

  await p.evaluate(`window.__e2eSession = []; window.surgiflow.session.onEvent((e) => window.__e2eSession.push(e)); true`);
  await p.click('Start session');
  const sessionId = await p.waitFor(`(location.pathname.match(/^\\/sessions?\\/([0-9a-f-]{36})/) || [])[1]`, 'session page');
  check(`${tag}: session created and runtime launched`, !!sessionId, `session ${sessionId}`);
  return sessionId;
}

async function scenarioComplete() {
  const shell = await launchShell('complete');
  try {
    const { p } = shell;
    const id = await loginInstallPrepare(p, 'complete');
    await p.screenshot('complete-active');
    await p.waitFor(`location.pathname === '/sessions/${id}' && document.body.innerText.includes('Completion status')`, 'result page', 30_000);
    const events = await p.evaluate('window.__e2eSession');
    check('complete: fake runtime reported ended/completed', events.some((e) => e.type === 'ended' && e.status === 'completed'), events.map((e) => e.type + (e.status ? `:${e.status}` : '') + (e.phase ? `:${e.phase}` : '')).join(' > '));
    const status = await p.evaluate(`(() => { const dt = [...document.querySelectorAll('dt')].find((d) => d.innerText.trim() === 'Completion status'); return dt?.nextElementSibling?.innerText.trim(); })()`);
    check('complete: result page shows status Completed', /^Completed$/i.test(status ?? ''), `shown: ${status}`);
    await p.screenshot('complete-result');
    verifyInstalledFolder(shell.userData);
    return { mode: 'complete', sessionId: id };
  } catch (e) {
    await failureEvidence(shell, e);
    throw e;
  } finally { await shell.close(); }
}

async function scenarioCrash() {
  const shell = await launchShell('crash');
  try {
    const { p } = shell;
    const id = await loginInstallPrepare(p, 'crash');
    await p.waitFor(`document.body.innerText.includes('The simulation stopped unexpectedly')`, 'recovery panel', 30_000);
    check('crash: recovery panel appears', true);
    check('crash: checkpoint offered', await p.evaluate(`document.body.innerText.includes('A checkpoint was saved')`));
    await p.screenshot('crash-recovery');

    // Resume relaunches the stand-in with resumeFrom = last checkpoint; in 'crash' mode it crashes again.
    const before = (await p.evaluate('window.__e2eSession')).filter((e) => e.type === 'crashed').length;
    await p.click('Resume from checkpoint');
    await p.waitFor(`window.__e2eSession.filter((e) => e.type === 'crashed').length > ${before}`, 'resumed run reported', 30_000);
    await p.waitFor(`document.body.innerText.includes('The simulation stopped unexpectedly')`, 'recovery panel after resume');
    check('crash: resume from checkpoint relaunched the runtime (stand-in crashed again, as its mode dictates)', true);
    await p.screenshot('crash-after-resume');

    const resumedId = await p.evaluate(`(location.pathname.match(/^\\/session\\/([0-9a-f-]{36})/) || [])[1]`);
    check('crash: resume created a new linked session', resumedId && resumedId !== id, `session ${resumedId}`);
    await p.click('End as interrupted');
    await p.waitFor(`document.body.innerText.includes('End as interrupted?')`, 'confirm dialog');
    await p.screenshot('crash-confirm-interrupted');
    await p.click('End as interrupted', { last: true }); // the dialog's confirm button
    await p.waitFor(`location.pathname === '/sessions/${resumedId}' && document.body.innerText.includes('Completion status')`, 'result page', 30_000);
    const status = await p.evaluate(`(() => { const dt = [...document.querySelectorAll('dt')].find((d) => d.innerText.trim() === 'Completion status'); return dt?.nextElementSibling?.innerText.trim(); })()`);
    check('crash: session ended as Interrupted (never Completed)', /^Interrupted$/i.test(status ?? ''), `shown: ${status}`);
    await p.screenshot('crash-result');
    return { mode: 'crash', sessionId: id, resumedSessionId: resumedId };
  } catch (e) {
    await failureEvidence(shell, e);
    throw e;
  } finally { await shell.close(); }
}

async function failureEvidence(shell, e) {
  console.error(`--- failure in ${shell.userData}: ${e.message}`);
  const t = await shell.p.text().catch(() => '(no page)');
  console.error(`--- page text:
${String(t).slice(0, 1500)}`);
  console.error(`--- shell output:
${shell.log.join('').slice(-1500)}`);
  await shell.p.screenshot('FAILED').catch(() => {});
}

// Contract 2: an installed version folder holds only the listed files + manifest.json + manifest.sig.
function verifyInstalledFolder(userData) {
  const dir = path.join(userData, 'data', 'cache', 'packages', PKG.id, PKG.version);
  const bytes = fs.readFileSync(path.join(dir, 'manifest.json'));
  const m = JSON.parse(bytes);
  const allowed = new Set([...m.files.map((f) => f.path), 'manifest.json', 'manifest.sig']);
  const actual = fs.readdirSync(dir, { recursive: true }).map(String).filter((f) => fs.statSync(path.join(dir, f)).isFile()).map((f) => f.split(path.sep).join('/'));
  const extra = actual.filter((f) => !allowed.has(f));
  check('installed folder holds only listed files + manifest.json + manifest.sig', extra.length === 0 && actual.length === allowed.size, actual.sort().join(', '));
  const bad = m.files.filter((f) => crypto.createHash('sha256').update(fs.readFileSync(path.join(dir, f.path))).digest('hex') !== f.sha256);
  const key = crypto.createPublicKey(fs.readFileSync(path.join(DESKTOP, 'config', 'package-signing-public.pem')));
  const sig = Buffer.from(fs.readFileSync(path.join(dir, 'manifest.sig'), 'utf8').trim(), 'base64');
  check('installed files match manifest hashes and manifest.sig verifies', bad.length === 0 && crypto.verify(null, bytes, key, sig));
}

// ---------------------------------------------------------------- main
async function main() {
  fs.mkdirSync(SHOTS, { recursive: true });
  fs.mkdirSync(WORK, { recursive: true });
  check('trainee credentials present in Code/backend/.env', TRAINEE.email && TRAINEE.password?.length >= 12);
  const health = await fetch(new URL('/healthz', API)).then((r) => r.ok, () => false);
  check(`backend healthy at ${new URL(API).origin}`, health);
  // Code/frontend appends /api/v1 itself: dist must be built with VITE_API_BASE_URL=<origin> (see Code/tools/e2e/README.md).
  const assets = path.join(ROOT, 'Code', 'frontend', 'dist', 'assets');
  const bundle = fs.existsSync(assets) ? fs.readdirSync(assets).filter((f) => f.endsWith('.js')).map((f) => fs.readFileSync(path.join(assets, f), 'utf8')).join('') : '';
  const origin = new URL(API).origin;
  check(`Code/frontend/dist built for ${origin}`, bundle.includes(`"${origin}"`) || bundle.includes(`\`${origin}`) || bundle.includes(`'${origin}'`));
  const sessions = [];
  sessions.push(await scenarioComplete());
  sessions.push(await scenarioCrash());
  return sessions;
}

let code = 1;
let sessions = [];
try {
  sessions = await main();
  code = results.every((r) => r.ok) ? 0 : 1;
} catch (e) {
  console.error(`E2E FAILED: ${e.message}`);
}
fs.writeFileSync(path.join(WORK, 'last-run.json'), JSON.stringify({ at: new Date().toISOString(), passed: code === 0, sessions, results }, null, 2));
console.log(`\n${results.filter((r) => r.ok).length}/${results.length} assertions passed -> exit ${code}`);
process.exit(code);
