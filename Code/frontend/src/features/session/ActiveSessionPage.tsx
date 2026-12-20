import { useCallback, useEffect, useRef, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { CirclePause, CirclePlay, MonitorPlay, RotateCcw, Square } from 'lucide-react';
import { useAsync } from '../../app/useAsync';
import { Banner, Button, ButtonLink, Card, ConfirmDialog, EmptyState, ErrorState, Skeleton, StatusBadge, useToast, type Tone } from '../../design';
import { api, type EndSessionInput } from '../../services/api';
import { BROWSER_PREVIEW_MESSAGE, getBridge, type RuntimeEvent } from '../../services/bridge';
import { toError } from '../../services/errors';
import type { SessionDetail } from '../../services/types';
import { formatClock } from '../shared/labels';
import s from './ActiveSession.module.css';

type Phase = 'connecting' | 'loading' | 'running' | 'paused' | 'ending' | 'crashed';

const PHASE: Record<Phase, { tone: Tone; label: string }> = {
  connecting: { tone: 'neutral', label: 'Connecting to runtime' },
  loading: { tone: 'info', label: 'Loading' },
  running: { tone: 'success', label: 'Running' },
  paused: { tone: 'warning', label: 'Paused' },
  ending: { tone: 'neutral', label: 'Ending' },
  crashed: { tone: 'critical', label: 'Runtime stopped unexpectedly' },
};

/** Elapsed time from the last runtime `state` frame, advanced locally between frames while running. */
function useClock(base: { ms: number; at: number }, running: boolean): number {
  const [, force] = useState(0);
  useEffect(() => {
    if (!running) return;
    const t = setInterval(() => force((n) => n + 1), 500);
    return () => clearInterval(t);
  }, [running]);
  return running ? base.ms + (performance.now() - base.at) : base.ms;
}

function Running({ session }: { session: SessionDetail }) {
  const { bridge } = getBridge();
  const navigate = useNavigate();
  const toast = useToast();
  const [phase, setPhase] = useState<Phase>('connecting');
  const [clockBase, setClockBase] = useState({ ms: 0, at: performance.now() });
  const [hasCheckpoint, setHasCheckpoint] = useState(false);
  const [runtimeError, setRuntimeError] = useState<string | null>(null);
  const [confirm, setConfirm] = useState<null | 'end' | 'interrupt'>(null);
  const [busy, setBusy] = useState(false);
  const finished = useRef(false);
  const elapsed = useClock(clockBase, phase === 'running');

  const finish = useCallback(
    async (input: EndSessionInput) => {
      if (finished.current) return;
      finished.current = true;
      setBusy(true);
      try {
        await api.endSession(session.id, input);
        navigate(`/sessions/${session.id}`, { replace: true });
      } catch (e) {
        finished.current = false;
        setBusy(false);
        setConfirm(null);
        setRuntimeError(`The session could not be saved: ${toError(e).message}`);
      }
    },
    [navigate, session.id],
  );

  // surgical mode + notification suppression while the runtime window is active
  useEffect(() => {
    const root = document.documentElement;
    root.dataset.mode = 'surgical';
    toast.setSuppressed(true);
    return () => {
      delete root.dataset.mode;
      toast.setSuppressed(false);
    };
  }, [toast]);

  useEffect(
    () =>
      bridge.session.onEvent((e: RuntimeEvent) => {
        switch (e.type) {
          case 'state':
            setPhase(e.phase);
            setClockBase({ ms: e.elapsedMs, at: performance.now() });
            break;
          case 'crashed':
            setPhase('crashed');
            setHasCheckpoint(e.hasCheckpoint);
            break;
          case 'error':
            setRuntimeError(`${e.message} (${e.code})`);
            break;
          case 'ended':
            void finish({ status: e.status, summary: { ...e.summary } });
            break;
        }
      }),
    [bridge, finish],
  );

  const act = async (fn: () => Promise<void>) => {
    setRuntimeError(null);
    try {
      await fn();
    } catch (e) {
      setRuntimeError(toError(e).message);
    }
  };

  const endByUser = async () => {
    setBusy(true);
    try {
      await bridge.session.terminate();
    } catch {
      // runtime already gone: still record the user's decision below
    }
    await finish({ status: 'aborted', summary: { reason: 'ended_by_user' } });
  };

  // Crash recovery runs as a NEW session linked to this one; this session stays interrupted and is never completed.
  const resumeFromCheckpoint = () =>
    act(async () => {
      setBusy(true);
      try {
        const { simulationId, version, device } = session;
        await api.endSession(session.id, { status: 'interrupted', summary: { reason: 'runtime_crash' } }); // idempotent
        const next = await api.createSession({ simulationId, version, device, resumedFromSessionId: session.id });
        finished.current = true; // runtime events from here on belong to the new session's page
        try {
          await bridge.session.launch({ sessionId: next.id, simulationId, version, resumeFromSessionId: session.id });
        } catch (e) {
          finished.current = false;
          await api.endSession(next.id, { status: 'aborted', summary: { reason: 'launch_failed' } }).catch(() => undefined);
          throw e;
        }
        navigate(`/session/${next.id}/active`, { replace: true });
      } finally {
        setBusy(false);
      }
    });

  const status = PHASE[phase];
  const canPause = phase === 'running' || phase === 'paused';

  return (
    <div className={s.root}>
      <header className={s.bar} aria-label="Session controls">
        <span className={s.title}>{session.simulationTitle}</span>
        <span role="status">
          <StatusBadge tone={status.tone} label={status.label} />
        </span>
        <span className={s.clock} role="timer" aria-label="Elapsed time">
          {formatClock(elapsed)}
        </span>
        <span className={s.spacer} />
        {canPause && (
          <Button
            icon={phase === 'paused' ? CirclePlay : CirclePause}
            onClick={() => void act(() => (phase === 'paused' ? bridge.session.resume() : bridge.session.pause()))}
          >
            {phase === 'paused' ? 'Resume' : 'Pause'}
          </Button>
        )}
        {phase !== 'crashed' && (
          <Button variant="danger" icon={Square} onClick={() => setConfirm('end')} disabled={busy || phase === 'ending'}>
            End session
          </Button>
        )}
      </header>

      <main id="main" className={s.body}>
        <div className={s.panel}>
          {runtimeError && (
            <Banner tone="critical" title="Runtime problem">
              {runtimeError}
            </Banner>
          )}
          {phase === 'crashed' ? (
            <Card title="The simulation stopped unexpectedly">
              <p>
                The session has been kept as <strong>interrupted</strong>. It will never be recorded as completed.
              </p>
              {hasCheckpoint ? (
                <p>A checkpoint was saved. You can resume from it, or end the session now.</p>
              ) : (
                <p>No checkpoint was saved, so the session cannot be resumed.</p>
              )}
              <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
                {hasCheckpoint && (
                  <Button variant="primary" icon={RotateCcw} onClick={() => void resumeFromCheckpoint()} disabled={busy}>
                    Resume from checkpoint
                  </Button>
                )}
                <Button onClick={() => setConfirm('interrupt')} disabled={busy}>
                  End as interrupted
                </Button>
              </div>
            </Card>
          ) : phase === 'connecting' || phase === 'loading' ? (
            <EmptyState icon={MonitorPlay} title="Starting the simulation">
              <p>It opens in its own window. The first start on a computer can take up to a minute.</p>
            </EmptyState>
          ) : (
            <EmptyState icon={MonitorPlay} title="Simulation running in the runtime window">
              <p>Use the session bar above to pause or end. Notifications are paused until the session ends.</p>
            </EmptyState>
          )}
        </div>
      </main>

      <ConfirmDialog
        open={confirm === 'end'}
        title="End this session?"
        message={<p>The simulation will close and this session will be recorded as <strong>aborted</strong>. This cannot be undone.</p>}
        confirmLabel="End session"
        tone="danger"
        busy={busy}
        onCancel={() => setConfirm(null)}
        onConfirm={() => void endByUser()}
      />
      <ConfirmDialog
        open={confirm === 'interrupt'}
        title="End as interrupted?"
        message={<p>The session will be closed and recorded as <strong>interrupted</strong>. You will not be able to resume it.</p>}
        confirmLabel="End as interrupted"
        tone="danger"
        busy={busy}
        onCancel={() => setConfirm(null)}
        onConfirm={() => void finish({ status: 'interrupted', summary: { reason: 'runtime_crash' } })}
      />
    </div>
  );
}

export function ActiveSessionPage() {
  const { id = '' } = useParams();
  const { kind } = getBridge();
  const state = useAsync(() => api.getSession(id), [id]);

  if (kind === 'unavailable')
    return (
      <main id="main" style={{ padding: 32 }}>
        <EmptyState title={BROWSER_PREVIEW_MESSAGE} action={<ButtonLink to="/sessions">Session history</ButtonLink>}>
          <p>Active sessions run in the SurgiFlow desktop application.</p>
        </EmptyState>
      </main>
    );
  if (state.status === 'loading')
    return (
      <main id="main" style={{ padding: 32 }}>
        <Skeleton count={3} height={24} />
      </main>
    );
  if (state.status === 'error')
    return (
      <main id="main" style={{ padding: 32 }}>
        <ErrorState title="Could not load this session" error={state.error} onRetry={state.reload} />
      </main>
    );
  if (state.data.status !== 'in_progress' && state.data.status !== 'created')
    return (
      <main id="main" style={{ padding: 32 }}>
        <EmptyState title="This session has already ended" action={<ButtonLink to={`/sessions/${id}`} variant="primary">Review session</ButtonLink>} />
      </main>
    );
  return <Running key={state.data.id} session={state.data} />;
}
