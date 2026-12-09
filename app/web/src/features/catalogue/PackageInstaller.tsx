import { useEffect, useState } from 'react';
import { Download, X } from 'lucide-react';
import { Banner, Button, ProgressBar, StatusBadge } from '../../design';
import { BROWSER_PREVIEW_MESSAGE, getBridge, type PackageProgress } from '../../services/bridge';
import { toError } from '../../services/errors';
import { formatBytes } from '../shared/labels';
import p from '../shared/page.module.css';

type State =
  | { kind: 'checking' }
  | { kind: 'not-installed' }
  | { kind: 'installed' }
  | { kind: 'working'; jobId: string | null; progress: PackageProgress | null }
  | { kind: 'failed'; message: string };

const STATE_LABEL: Record<PackageProgress['state'], string> = {
  queued: 'Queued',
  downloading: 'Downloading',
  verifying: 'Verifying signature and file hashes',
  installed: 'Installed',
  failed: 'Failed',
};

/** Install / download a simulation package through the desktop shell (bridge.packages). */
export function PackageInstaller({ simulationId, version, autoInstall = false, onInstalled }: {
  simulationId: string;
  version: string;
  /** Start the download as soon as the package is found missing (session prep). */
  autoInstall?: boolean;
  onInstalled?: () => void;
}) {
  const { bridge, kind } = getBridge();
  const [state, setState] = useState<State>({ kind: 'checking' });

  useEffect(() => {
    if (state.kind === 'not-installed' && autoInstall && kind !== 'unavailable') void install();
    if (state.kind === 'installed') onInstalled?.();
    // eslint-disable-next-line react-hooks/exhaustive-deps -- react to state transitions only
  }, [state.kind]);

  useEffect(() => {
    let live = true;
    bridge.packages.list().then(
      (list) => {
        if (live) setState(list.some((x) => x.id === simulationId && x.version === version) ? { kind: 'installed' } : { kind: 'not-installed' });
      },
      (e: unknown) => {
        if (live) setState({ kind: 'failed', message: toError(e).message });
      },
    );
    return () => {
      live = false;
    };
  }, [bridge, simulationId, version]);

  useEffect(
    () =>
      bridge.packages.onProgress((pr) => {
        setState((prev) => {
          if (prev.kind !== 'working' || (prev.jobId !== null && prev.jobId !== pr.jobId)) return prev;
          if (pr.state === 'installed') return { kind: 'installed' };
          if (pr.state === 'failed') return { kind: 'failed', message: pr.error ?? 'Installation failed.' };
          return { kind: 'working', jobId: pr.jobId, progress: pr };
        });
      }),
    [bridge],
  );

  const install = async () => {
    setState({ kind: 'working', jobId: null, progress: null });
    try {
      const { jobId } = await bridge.packages.install(simulationId, version);
      setState((prev) => (prev.kind === 'working' && prev.jobId === null ? { ...prev, jobId } : prev));
    } catch (e) {
      setState({ kind: 'failed', message: toError(e).message });
    }
  };

  const cancel = async (jobId: string) => {
    try {
      await bridge.packages.cancel(jobId);
    } catch (e) {
      setState({ kind: 'failed', message: toError(e).message });
    }
  };

  if (kind === 'unavailable')
    return (
      <Banner tone="info" title={BROWSER_PREVIEW_MESSAGE}>
        Packages are downloaded and verified by the SurgiFlow desktop application.
      </Banner>
    );

  switch (state.kind) {
    case 'checking':
      return <ProgressBar label="Checking installed packages" value={null} detail="Checking installed packages…" />;
    case 'installed':
      return <StatusBadge tone="success" label={`Installed: ${simulationId} ${version}`} />;
    case 'not-installed':
      return (
        <div className={p.row}>
          <StatusBadge tone="neutral" label="Not installed" />
          <Button variant="primary" icon={Download} onClick={() => void install()}>
            Install version {version}
          </Button>
        </div>
      );
    case 'working': {
      const pr = state.progress;
      const value = pr && pr.bytesTotal > 0 && pr.state === 'downloading' ? pr.bytesDone / pr.bytesTotal : null;
      const detail = pr
        ? `${STATE_LABEL[pr.state]}${pr.state === 'downloading' ? ` · ${formatBytes(pr.bytesDone)} of ${formatBytes(pr.bytesTotal)}` : ''}`
        : 'Starting…';
      return (
        <div className={p.stack}>
          <ProgressBar label={`Installing ${simulationId} ${version}`} value={value} detail={detail} />
          {state.jobId && (
            <div>
              <Button icon={X} size="small" onClick={() => state.jobId && void cancel(state.jobId)}>
                Cancel
              </Button>
            </div>
          )}
        </div>
      );
    }
    case 'failed':
      return (
        <Banner tone="critical" title="Package not installed" action={<Button onClick={() => void install()}>Try again</Button>}>
          {state.message}
        </Banner>
      );
  }
}
