import { useState } from 'react';
import { Copy, RefreshCw, Trash2 } from 'lucide-react';
import { useAuth } from '../../app/AuthContext';
import { usePrefs, type ThemePref } from '../../app/Preferences';
import { useAsync } from '../../app/useAsync';
import { Banner, Button, Card, Checkbox, ConfirmDialog, DataTable, EmptyState, Select, useToast, type Column } from '../../design';
import { BROWSER_PREVIEW_MESSAGE, getBridge, type InstalledPackage } from '../../services/bridge';
import { toError } from '../../services/errors';
import { AsyncView, PageHeader } from '../shared/AsyncView';
import { ROLE_LABEL, formatBytes, formatDateTime } from '../shared/labels';
import pkg from '../../../package.json';
import p from '../shared/page.module.css';

function Profile() {
  const { user } = useAuth();
  if (!user) return null;
  return (
    <Card title="Profile">
      <dl className={p.meta}>
        <dt>Name</dt>
        <dd>{user.name}</dd>
        <dt>Email</dt>
        <dd>{user.email}</dd>
        <dt>Organisation</dt>
        <dd>{user.organisation.name}</dd>
        <dt>Roles</dt>
        <dd>{user.roles.map((r) => ROLE_LABEL[r]).join(', ')}</dd>
      </dl>
      <p className={`${p.muted} ${p.small}`}>Profile details are managed by your organisation administrator.</p>
    </Card>
  );
}

function Display() {
  const prefs = usePrefs();
  return (
    <Card title="Display">
      <Checkbox
        label="Reduce motion"
        hint="Turns off animations and transitions in SurgiFlow. Your operating system setting is always respected as well."
        checked={prefs.reducedMotion}
        onChange={(e) => prefs.setReducedMotion(e.target.checked)}
      />
      <Select
        label="Workspace appearance"
        hint="The workspace is light by default. Active simulation sessions always use the dark surgical display."
        value={prefs.theme}
        onChange={(e) => prefs.setTheme(e.target.value as ThemePref)}
        options={[
          { value: 'light', label: 'Light (default)' },
          { value: 'system', label: 'Follow operating system' },
        ]}
      />
    </Card>
  );
}

function Storage() {
  const { bridge, kind } = getBridge();
  const toast = useToast();
  const state = useAsync(() => bridge.packages.list(), [bridge]);
  const [target, setTarget] = useState<InstalledPackage | null>(null);
  const [busy, setBusy] = useState(false);
  const canRemove = typeof bridge.packages.remove === 'function';

  const confirmRemove = async () => {
    if (!target || !bridge.packages.remove) return;
    setBusy(true);
    try {
      await bridge.packages.remove(target.id, target.version);
      toast.push({ tone: 'success', message: `Removed ${target.id} ${target.version}.` });
      setTarget(null);
      state.reload();
    } catch (e) {
      toast.push({ tone: 'critical', message: `Could not remove the package: ${toError(e).message}` });
    } finally {
      setBusy(false);
    }
  };

  const columns: Column<InstalledPackage>[] = [
    { key: 'id', header: 'Package', render: (r) => <code>{r.id}</code>, sortValue: (r) => r.id },
    { key: 'version', header: 'Version', render: (r) => r.version },
    { key: 'size', header: 'Size', render: (r) => formatBytes(r.sizeBytes), sortValue: (r) => r.sizeBytes },
    { key: 'installed', header: 'Installed', render: (r) => formatDateTime(r.installedAt), sortValue: (r) => r.installedAt },
    {
      key: 'actions',
      header: 'Actions',
      render: (r) => (
        <Button
          size="small"
          variant="secondary"
          icon={Trash2}
          disabled={!canRemove}
          title={canRemove ? undefined : 'The desktop application does not support removing packages yet.'}
          onClick={() => setTarget(r)}
        >
          Remove {r.id} {r.version}
        </Button>
      ),
    },
  ];

  return (
    <Card title="Storage and offline packages">
      {kind === 'unavailable' ? (
        <Banner tone="info" title={BROWSER_PREVIEW_MESSAGE}>
          Offline packages are stored by the SurgiFlow desktop application.
        </Banner>
      ) : (
        <AsyncView state={state} errorTitle="Could not list installed packages">
          {(list) =>
            list.length === 0 ? (
              <EmptyState title="No packages installed">Install packages from a simulation's details page.</EmptyState>
            ) : (
              <>
                {!canRemove && <p className={p.muted}>Removing packages is not supported by this version of the desktop application.</p>}
                <p className={p.muted}>Total: {formatBytes(list.reduce((n, x) => n + x.sizeBytes, 0))}</p>
                <DataTable caption="Installed packages" columns={columns} rows={list} rowKey={(r) => `${r.id}@${r.version}`} />
              </>
            )
          }
        </AsyncView>
      )}
      <ConfirmDialog
        open={target !== null}
        title="Remove offline package?"
        message={
          <p>
            {target?.id} {target?.version} will be deleted from this device. You can install it again later from the simulation details page.
          </p>
        }
        confirmLabel="Remove package"
        tone="danger"
        busy={busy}
        onCancel={() => setTarget(null)}
        onConfirm={() => void confirmRemove()}
      />
    </Card>
  );
}

function About() {
  const { bridge, kind } = getBridge();
  const toast = useToast();
  const state = useAsync(() => Promise.all([bridge.app.version(), bridge.runtime.status()]), [bridge]);
  const [checking, setChecking] = useState(false);

  const checkUpdate = async () => {
    setChecking(true);
    try {
      const r = await bridge.app.checkForUpdate();
      toast.push({ tone: 'info', message: r.available ? `Update available: ${r.version ?? 'new version'}.` : 'SurgiFlow is up to date.' });
    } catch (e) {
      toast.push({ tone: 'warning', message: toError(e).message });
    } finally {
      setChecking(false);
    }
  };

  const copyDiagnostics = async (appVersion: string, runtime: string) => {
    const text = [`SurgiFlow web UI ${pkg.version}`, `Desktop app: ${appVersion}`, `Runtime: ${runtime}`, `Bridge: ${kind}`, `User agent: ${navigator.userAgent}`].join('\n');
    try {
      await navigator.clipboard.writeText(text);
      toast.push({ tone: 'success', message: 'Version details copied to the clipboard.' });
    } catch {
      toast.push({ tone: 'warning', message: 'Could not access the clipboard. Select and copy the versions shown instead.' });
    }
  };

  return (
    <Card title="About and support">
      <AsyncView state={state} skeletonRows={3}>
        {([appVersion, runtime]) => {
          const runtimeText = runtime.installed ? `installed (${runtime.version ?? 'unknown version'})` : 'not installed';
          return (
            <>
              <dl className={p.meta}>
                <dt>Web UI</dt>
                <dd>{pkg.version}</dd>
                <dt>Desktop app</dt>
                <dd>{appVersion}</dd>
                <dt>Simulation runtime</dt>
                <dd>{runtimeText}</dd>
              </dl>
              <div className={p.row}>
                <Button icon={RefreshCw} onClick={() => void checkUpdate()} disabled={checking || kind === 'unavailable'}>
                  {checking ? 'Checking…' : 'Check for updates'}
                </Button>
                <Button icon={Copy} onClick={() => void copyDiagnostics(appVersion, runtimeText)}>
                  Copy version details
                </Button>
              </div>
            </>
          );
        }}
      </AsyncView>
      <p className={p.muted}>For help, contact your organisation administrator and include the version details above.</p>
    </Card>
  );
}

export function SettingsPage() {
  return (
    <div className={p.page}>
      <PageHeader title="Settings" />
      <Profile />
      <Display />
      <Storage />
      <About />
    </div>
  );
}
