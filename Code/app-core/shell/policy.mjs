// Pure security policy for the Electron shell (no electron import, so node:test can cover it).
import path from 'node:path';
import fs from 'node:fs';

export const APP_HOST = 'surgiflow';

// WHATWG URL gives origin "null" for non-special schemes like app:, so compare scheme + host instead.
export function isAppUrl(url) {
  try {
    const u = new URL(url);
    return u.protocol === 'app:' && u.host === APP_HOST;
  } catch {
    return false;
  }
}

/** Maps an app:// request to a file inside webRoot (SPA fallback to index.html), or null to refuse. */
export function resolveAppFile(webRoot, reqUrl) {
  if (!isAppUrl(reqUrl)) return null;
  let rel;
  try { rel = decodeURIComponent(new URL(reqUrl).pathname); } catch { return null; }
  if (rel === '/') rel = '/index.html';
  const file = path.resolve(webRoot, '.' + rel);
  if (!file.startsWith(webRoot + path.sep)) return null;
  const isFile = (() => { try { return fs.statSync(file).isFile(); } catch { return false; } })();
  return isFile ? file : path.join(webRoot, 'index.html'); // directories never get a listing
}
