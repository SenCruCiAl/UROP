// App update check: compare our version with the backend's latest. Never downloads or installs anything.
const SEMVER_RE = /^v?(\d+)\.(\d+)\.(\d+)(?:-([0-9A-Za-z.-]+))?(?:\+[0-9A-Za-z.-]+)?$/;

/** Semver 2.0 precedence: returns -1, 0 or 1. Throws on invalid input. */
export function compareSemver(a, b) {
  const pa = SEMVER_RE.exec(String(a).trim());
  const pb = SEMVER_RE.exec(String(b).trim());
  if (!pa || !pb) throw new Error(`invalid semver: ${!pa ? a : b}`);
  for (let i = 1; i <= 3; i++) {
    const d = Number(pa[i]) - Number(pb[i]);
    if (d) return Math.sign(d);
  }
  const ra = pa[4], rb = pb[4];
  if (!ra || !rb) return ra === rb ? 0 : ra ? -1 : 1; // a release outranks its prereleases
  const xa = ra.split('.'), xb = rb.split('.');
  for (let i = 0; i < Math.max(xa.length, xb.length); i++) {
    if (xa[i] === undefined) return -1;
    if (xb[i] === undefined) return 1;
    const na = /^\d+$/.test(xa[i]), nb = /^\d+$/.test(xb[i]);
    if (na && nb) { const d = Number(xa[i]) - Number(xb[i]); if (d) return Math.sign(d); }
    else if (na !== nb) return na ? -1 : 1;
    else if (xa[i] !== xb[i]) return xa[i] < xb[i] ? -1 : 1;
  }
  return 0;
}

/** URL of the contract route GET /api/v1/app/latest?platform=&channel= */
export function latestUrl(apiBaseUrl, { platform = `${process.platform}-${process.arch}`, channel = 'stable' } = {}) {
  const q = new URLSearchParams({ platform, channel });
  return `${apiBaseUrl.replace(/\/$/, '')}/app/latest?${q}`;
}

/**
 * Bridge app.checkForUpdate() shape. The route returns JSON {version, minSupported, notesUrl}.
 * Network failure or a malformed reply means "no update known", never an error dialog.
 */
export async function checkForUpdate({ currentVersion, apiBaseUrl, platform, channel, fetch = globalThis.fetch, getHeaders = () => ({}) }) {
  try {
    const res = await fetch(latestUrl(apiBaseUrl, { platform, channel }), { headers: await getHeaders() });
    if (!res.ok) return { available: false };
    const { version } = await res.json();
    return compareSemver(version, currentVersion) > 0 ? { available: true, version } : { available: false };
  } catch {
    return { available: false };
  }
}
