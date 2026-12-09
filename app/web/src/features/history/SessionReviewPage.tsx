import { Link, useParams } from 'react-router-dom';
import { ArrowLeft } from 'lucide-react';
import { useAsync } from '../../app/useAsync';
import { Banner, ButtonLink, Card, EmptyState } from '../../design';
import { api } from '../../services/api';
import type { SessionDetail } from '../../services/types';
import { AsyncView, PageHeader } from '../shared/AsyncView';
import { SessionStatusBadge } from '../shared/badges';
import { formatClock, formatDateTime, formatDuration } from '../shared/labels';
import p from '../shared/page.module.css';

/** Only facts derived directly from recorded data. No scores, grades or competence judgements. */
function recordedMeasurements(s: SessionDetail): { label: string; value: string }[] {
  const count = (name: string) => s.events.filter((e) => e.name === name).length;
  return [
    { label: 'Recorded duration', value: formatDuration(s.durationMs) },
    { label: 'Recorded events', value: String(Math.max(s.eventCount, s.events.length)) },
    { label: 'Steps started', value: String(count('step_started')) },
    { label: 'Steps completed', value: String(count('step_completed')) },
    { label: 'Pauses', value: String(count('paused')) },
  ];
}

const fmtData = (d: Record<string, unknown>) =>
  Object.entries(d)
    .map(([k, v]) => `${k}: ${typeof v === 'object' ? JSON.stringify(v) : String(v)}`)
    .join(', ');

export function Review({ session }: { session: SessionDetail }) {
  return (
    <>
      <PageHeader title={session.simulationTitle} subtitle={`Session ${session.id}`} actions={<SessionStatusBadge status={session.status} />} />

      <Banner tone="info" title="These results do not establish clinical competence">
        This review shows what the simulation recorded. It is not an assessment and must not be used as evidence of clinical skill or competence.
      </Banner>

      {session.status === 'interrupted' && (
        <Banner tone="warning" title="Interrupted session">
          The runtime stopped before the session ended. Only events recorded up to that point are shown.
        </Banner>
      )}
      {session.status === 'aborted' && (
        <Banner tone="warning" title="Aborted session">
          This session was ended before the simulation finished.
        </Banner>
      )}

      <div className={p.twoCol}>
        <Card title="Recorded events">
          {session.eventCount > session.events.length && (
            <p className={`${p.muted} ${p.small}`}>Showing the first {session.events.length} of {session.eventCount} recorded events.</p>
          )}
          {session.events.length === 0 ? (
            <EmptyState title="No events were recorded" />
          ) : (
            <ol className={p.timeline} aria-label="Session events in time order">
              {[...session.events]
                .sort((a, b) => a.t - b.t)
                .map((e) => (
                  <li key={e.seq}>
                    <span className="mono">{formatClock(e.t)}</span> <strong>{e.name}</strong>
                    {Object.keys(e.data).length > 0 && <div className={`${p.muted} ${p.small}`}>{fmtData(e.data)}</div>}
                  </li>
                ))}
            </ol>
          )}
        </Card>

        <div className={p.stack}>
          <Card title="Session">
            <dl className={p.meta}>
              <dt>Session ID</dt>
              <dd className="mono">{session.id}</dd>
              {session.resumedFromSessionId && (
                <>
                  <dt>Resumed from</dt>
                  <dd className="mono">
                    <Link to={`/sessions/${encodeURIComponent(session.resumedFromSessionId)}`}>{session.resumedFromSessionId}</Link>
                  </dd>
                </>
              )}
              <dt>Simulation version</dt>
              <dd>{session.version}</dd>
              <dt>Completion status</dt>
              <dd>
                <SessionStatusBadge status={session.status} />
              </dd>
              <dt>Device</dt>
              <dd>{session.device}</dd>
              <dt>Started</dt>
              <dd>{formatDateTime(session.startedAt)}</dd>
              <dt>Ended</dt>
              <dd>{formatDateTime(session.endedAt)}</dd>
            </dl>
          </Card>

          <Card title="Measurements (from recorded data)">
            <dl className={p.meta}>
              {recordedMeasurements(session).map((m) => (
                <div key={m.label} style={{ display: 'contents' }}>
                  <dt>{m.label}</dt>
                  <dd>{m.value}</dd>
                </div>
              ))}
            </dl>
            {session.summary && (
              <>
                <h3 className={p.sectionTitle}>Summary reported by the runtime</h3>
                <dl className={p.meta}>
                  {Object.entries(session.summary).map(([k, v]) => (
                    <div key={k} style={{ display: 'contents' }}>
                      <dt>{k}</dt>
                      <dd>{String(v)}</dd>
                    </div>
                  ))}
                </dl>
              </>
            )}
          </Card>

          <Card title="Replay">
            {session.replaySupported ? (
              <p>Replay is supported for this session.</p>
            ) : (
              <p className={p.muted}>Replay is not available in this version.</p>
            )}
          </Card>
        </div>
      </div>
    </>
  );
}

export function SessionReviewPage() {
  const { id = '' } = useParams();
  const state = useAsync(() => api.getSession(id), [id]);
  return (
    <div className={p.page}>
      <div>
        <ButtonLink to="/sessions" variant="ghost" size="small" icon={ArrowLeft}>
          Session history
        </ButtonLink>
      </div>
      <AsyncView state={state} errorTitle="Could not load this session">
        {(s) => <Review session={s} />}
      </AsyncView>
    </div>
  );
}
