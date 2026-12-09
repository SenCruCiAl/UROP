import { useCallback, useEffect, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { ArrowLeft, RefreshCw } from 'lucide-react';
import { MOBILE_QUERY, useAsync, useMediaQuery } from '../../app/useAsync';
import { Banner, Button, ButtonLink, Card, ProgressBar } from '../../design';
import { api } from '../../services/api';
import { getBridge, type ReadinessCheck } from '../../services/bridge';
import { toError } from '../../services/errors';
import type { SimulationDetail } from '../../services/types';
import { UseDesktopNotice } from '../catalogue/SimulationDetailsPage';
import { PackageInstaller } from '../catalogue/PackageInstaller';
import { AsyncView, PageHeader } from '../shared/AsyncView';
import { ValidationBadge } from '../shared/badges';
import { ReadinessGate } from './ReadinessGate';
import { ProcedureStatusBadge, ProcedureSteps } from '../catalogue/ProcedurePanel';
import p from '../shared/page.module.css';

type Readiness = { status: 'checking' } | { status: 'done'; checks: ReadinessCheck[] } | { status: 'error'; message: string };

function Prepare({ sim }: { sim: SimulationDetail }) {
  const { bridge } = getBridge();
  const navigate = useNavigate();
  const coarse = useMediaQuery('(pointer: coarse)');
  const [readiness, setReadiness] = useState<Readiness>({ status: 'checking' });
  const [starting, setStarting] = useState(false);
  const [launchError, setLaunchError] = useState<string | null>(null);
  const version = sim.latestVersion;

  const runCheck = useCallback(async (): Promise<ReadinessCheck[] | null> => {
    setReadiness({ status: 'checking' });
    try {
      const { checks } = await bridge.readiness.check(sim.id, version);
      setReadiness({ status: 'done', checks });
      return checks;
    } catch (e) {
      setReadiness({ status: 'error', message: toError(e).message });
      return null;
    }
  }, [bridge, sim.id, version]);

  useEffect(() => {
    void runCheck();
  }, [runCheck]);

  const start = async () => {
    setStarting(true);
    setLaunchError(null);
    // re-check immediately before launch: never launch on a stale result
    const checks = await runCheck();
    if (!checks || checks.length === 0 || checks.some((c) => c.status === 'fail')) {
      setStarting(false);
      return;
    }
    let sessionId: string | null = null;
    try {
      const session = await api.createSession({ simulationId: sim.id, version, device: coarse ? 'tablet' : 'desktop' });
      sessionId = session.id;
      await bridge.session.launch({ sessionId, simulationId: sim.id, version });
      navigate(`/session/${sessionId}/active`);
    } catch (e) {
      setLaunchError(toError(e).message);
      // a created session that never launched is recorded as aborted, not left in progress
      if (sessionId) await api.endSession(sessionId, { status: 'aborted', summary: { reason: 'launch_failed' } }).catch(() => undefined);
      setStarting(false);
    }
  };

  const blockedReasons = sim.availability === 'available' ? [] : [`Simulation availability is “${sim.availability}”.`];

  return (
    <div className={p.twoCol}>
      <Card title="Readiness check" actions={<Button size="small" icon={RefreshCw} onClick={() => void runCheck()} disabled={readiness.status === 'checking' || starting}>Run again</Button>}>
        <p className={p.muted}>Hardware, simulation assets and the runtime are checked by the desktop application before launch.</p>
        {/* Downloads the package from the backend if missing, then re-checks, so Start is the only click needed. */}
        <PackageInstaller simulationId={sim.id} version={version} autoInstall onInstalled={() => void runCheck()} />
        {launchError && (
          <Banner tone="critical" title="The simulation did not start">
            {launchError}
          </Banner>
        )}
        {readiness.status === 'checking' && <ProgressBar label="Running readiness check" value={null} detail="Checking hardware, assets and runtime…" />}
        {readiness.status === 'error' && (
          <Banner tone="critical" title="Readiness check could not run">
            {readiness.message}
          </Banner>
        )}
        {readiness.status !== 'checking' && (
          <ReadinessGate
            checks={readiness.status === 'done' ? readiness.checks : []}
            onStart={() => void start()}
            starting={starting}
            blockedReasons={readiness.status === 'error' ? ['The readiness check did not complete.', ...blockedReasons] : blockedReasons}
          />
        )}
      </Card>
      <Card title="Before you start">
        <dl className={p.meta}>
          <dt>Simulation</dt>
          <dd>{sim.title}</dd>
          <dt>Version</dt>
          <dd>{version}</dd>
          <dt>Validation</dt>
          <dd>
            <ValidationBadge validation={sim.validation} />
          </dd>
          <dt>Estimated</dt>
          <dd>{sim.estimatedMinutes === null ? 'Not yet estimated' : `About ${sim.estimatedMinutes} min`}</dd>
        </dl>
        {sim.procedure && (
          <>
            <h3>Procedure steps</h3>
            <ProcedureStatusBadge status={sim.procedure.validationStatus} />
            <ProcedureSteps procedure={sim.procedure} />
          </>
        )}
        <ul className={p.list}>
          {sim.limitations.map((l) => (
            <li key={l}>{l}</li>
          ))}
        </ul>
        <p className={`${p.muted} ${p.small}`}>The simulation opens in its own runtime window. Notifications are paused while it runs.</p>
      </Card>
    </div>
  );
}

export function SessionPrepPage() {
  const { id = '' } = useParams();
  const mobile = useMediaQuery(MOBILE_QUERY);
  const state = useAsync(() => api.getSimulation(id), [id]);

  return (
    <div className={p.page}>
      <div>
        <ButtonLink to={`/library/${id}`} variant="ghost" size="small" icon={ArrowLeft}>
          Simulation details
        </ButtonLink>
      </div>
      <PageHeader title="Prepare session" subtitle={state.status === 'success' ? state.data.title : undefined} />
      {mobile ? (
        <UseDesktopNotice />
      ) : (
        <AsyncView state={state} errorTitle="Could not load this simulation">
          {(sim) => <Prepare sim={sim} />}
        </AsyncView>
      )}
    </div>
  );
}
