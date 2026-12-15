# 09 Security review (2026-11-18)

Four parallel reviews (Electron shell + desktop services, backend, web UI, Unity runtime + pipeline) using the installed
`ecc:security-review`, `ecc:fastapi-review`, `ecc:react-review`, `ecc:healthcare-phi-compliance` skills plus the
Electron security checklist. Every fix has a regression test that failed before and passes after. The lead re-ran all
suites afterwards.

## Fixed

| ID | Sev | Area | Issue | Fix |
|---|---|---|---|---|
| W1 | **Critical** | web | Production build fell back to the demo mock API: any password, incl. demo admins, was accepted | Mock API is dev/test only and stripped from `dist` |
| S1-01 | **Critical** (functional) | shell | IPC sender check compared `URL.origin` (`"null"` for `app://`), so every bridge call was rejected in the real shell | `shell/policy.mjs` `isAppUrl` |
| W2 | High | web | `?mockBridge=sim` / `?mockCrash` worked in production | Dev builds only |
| W3 | High | web | Refresh token in `sessionStorage` (readable by page scripts in the shell) | Memory only inside the shell |
| W4 | High (dev) | web | vitest/tinypool/vite advisories | vitest 4.1.12, vite 6.4.6 |
| S1-03 | High | desktop | Bearer token could go over plain http to a non-loopback backend | https required except loopback |
| F1 | High | backend | 49 advisories in pyjwt, cryptography, starlette, pytest | Upgraded; pip-audit clean |
| F2 | High | backend | Zip bomb in package ingest | Unpacked-size caps checked against the manifest |
| F3 | High | backend | JWT without `iss`/`aud`, free algorithm string | Claims required, HS256/384/512 only |
| F4 | High | backend | No per-account login limit (distributed guessing) | Per-account lockout across IPs |
| S4-01 | High | Unity | Junction/symlink in a package could redirect a listed file outside it | Any link rejects the package |
| L-01 | High (functional) | desktop + Unity | Shell wrote `.installed.json` into package folders; Unity rejects unlisted files, so every installed package would fail | Install record moved to `<cache>/installed/<id>/<version>.json` |
| L-02 | Med | desktop | Any local process could end a session by sending a bad hello first | Bad peer loses only its socket; launch deadline + early-exit report `handshake_failed` |
| S1-02, 04, 05, 06 | Med | desktop | `app://` directory listing + crash on bad `%`; redirects followed; download not capped at manifest size; wrong id/version manifest accepted | Fixed |
| F5-F10 | Med | backend | Security headers, public OpenAPI, no body-size cap, Range/seq overflow 500s, unaudited reads of others' sessions, CORS missing `app://surgiflow` | Fixed |
| S4-02..09 | Med/Low | Unity, pipeline | Verify/load TOCTOU, JSON parser crash on read thread, unbounded IPC queues, control chars/case in paths, recursion crash, `.blend` path (user name) in manifest | Fixed |
| S4-10 | Low | Unity | Release player ran without the shell | Release builds quit without IPC token (compile-checked only) |

## Open (accepted for now, tracked)

| ID | Sev | Issue | Next step |
|---|---|---|---|
| S4-12 | Med | Unity trusts whatever package folder the welcome names. **Partly fixed 2026-12-03:** Unity now refuses any packageDir outside `-sf-package-root` (links rejected; harness 86/86). Still open: shell not authenticated to Unity | Welcome proves token knowledge (e.g. HMAC of the token) |
| S4-11 | Med | glTF files can reference external URIs | Fix with glTFast install (block non-relative URIs) |
| S1-08 | Med | Electron fuses not applied | With the electron-builder installer step |
| O1 | Med | Audit log mutable in the database | Migration + separate DB role |
| O2 | Med | `--forwarded-allow-ips "*"` | Set to the real proxy at deployment |
| O3, O4 | Med | No JWT key rotation; refresh tokens slide forever | `kid` + previous keys; product decision on max session age |
| npm | High (dev only) | picomatch advisory, no patched version yet | Re-audit when one ships |
| Others | Low | Plain-text outbox, full env inherited by Unity, pre-auth buffer cap, global simulation ids, no uv lockfile, key-file permissions, lockout can be abused to lock a user out | See CONTEXT.md |

## Verification (lead re-run)

web build + 12/12 tests, `npm audit --omit=dev` 0; desktop 50/50; backend 91/91, pip-audit clean; pipeline 28 + 2 skipped;
Unity runtime 70/70 in the outside-Unity harness (Editor run blocked by licence); shell launches to `app://surgiflow/login`.
