import { Library, Play, Search } from 'lucide-react';
import { Link } from 'react-router-dom';
import { useAuth } from '../../app/AuthContext';
import { useAsync } from '../../app/useAsync';
import { Banner, ButtonLink, Card, DataTable, EmptyState, type Column } from '../../design';
import { api } from '../../services/api';
import { BROWSER_PREVIEW_MESSAGE, getBridge } from '../../services/bridge';
import type { SessionSummary, SimulationSummary } from '../../services/types';
import { AsyncView, PageHeader } from '../shared/AsyncView';
import { SessionStatusBadge, ValidationBadge } from '../shared/badges';
import { formatDateTime, formatDuration } from '../shared/labels';
import p from '../shared/page.module.css';

interface Recent {
  simulationId: string;
  title: string;
  lastAccessed: string;
  sessions: number;
}

function recentlyAccessed(sessions: SessionSummary[]): Recent[] {
  const map = new Map<string, Recent>();
  for (const s of sessions) {
    const r = map.get(s.simulationId);
    if (!r) map.set(s.simulationId, { simulationId: s.simulationId, title: s.simulationTitle, lastAccessed: s.startedAt, sessions: 1 });
    else {
      r.sessions += 1;
      if (s.startedAt > r.lastAccessed) r.lastAccessed = s.startedAt;
    }
  }
  return [...map.values()];
}

const recentColumns: Column<Recent>[] = [
  { key: 'title', header: 'Simulation', render: (r) => <Link to={`/library/${r.simulationId}`}>{r.title}</Link>, sortValue: (r) => r.title },
  { key: 'last', header: 'Last accessed', render: (r) => formatDateTime(r.lastAccessed), sortValue: (r) => r.lastAccessed },
  { key: 'count', header: 'Sessions', render: (r) => r.sessions, sortValue: (r) => r.sessions },
];

function ContinueCard({ session }: { session: SessionSummary | undefined }) {
  if (!session)
    return (
      <Card title="What you were working on">
        <EmptyState title="No sessions yet" action={<ButtonLink to="/library" variant="primary" icon={Search}>Browse simulations</ButtonLink>}>
          <p>Your most recent session will appear here.</p>
        </EmptyState>
      </Card>
    );
  const active = session.status === 'in_progress';
  return (
    <Card title="What you were working on" actions={<SessionStatusBadge status={session.status} />}>
      <p>
        <strong>{session.simulationTitle}</strong> (version {session.version})
      </p>
      <p className={p.muted}>
        Started {formatDateTime(session.startedAt)} · Duration {formatDuration(session.durationMs)}
      </p>
      {session.status === 'interrupted' && (
        <Banner tone="warning" title="This session was interrupted">
          The runtime stopped before the session ended. Review what was recorded.
        </Banner>
      )}
      <div className={p.row}>
        {active ? (
          <ButtonLink to={`/session/${session.id}/active`} variant="primary" icon={Play}>
            Return to session
          </ButtonLink>
        ) : (
          <ButtonLink to={`/sessions/${session.id}`} variant="primary">
            Review session
          </ButtonLink>
        )}
        <ButtonLink to="/sessions" variant="ghost">
          All sessions
        </ButtonLink>
      </div>
    </Card>
  );
}

function NextCard({ sims, sessions }: { sims: SimulationSummary[]; sessions: SessionSummary[] }) {
  const available = sims.filter((s) => s.availability === 'available');
  const completed = new Set(sessions.filter((s) => s.status === 'completed').map((s) => s.simulationId));
  const next = available.find((s) => !completed.has(s.id)) ?? available[0];
  return (
    <Card title="What next">
      {next ? (
        <>
          <p>
            <strong>{next.title}</strong>
          </p>
          <div className={p.row}>
            <ValidationBadge validation={next.validation} />
            <span className={p.muted}>v{next.latestVersion}</span>
          </div>
          <p className={p.muted}>{completed.has(next.id) ? 'You have completed this before. Practise again.' : 'Not yet completed.'}</p>
          <ButtonLink to={`/library/${next.id}`} icon={Play} variant="primary">
            View and prepare
          </ButtonLink>
        </>
      ) : (
        <EmptyState title="No simulations available">Ask your organisation administrator about access.</EmptyState>
      )}
    </Card>
  );
}

export function DashboardPage() {
  const { user } = useAuth();
  const bridge = getBridge();
  const state = useAsync(() => Promise.all([api.listSimulations({}), api.listSessions()]), []);
  const firstName = user?.name.split(' ')[0] ?? '';

  return (
    <div className={p.page}>
      <PageHeader title={`Welcome, ${firstName}`} subtitle={user?.organisation.name} />

      {/* notices: derived from real state, no separate notification service yet */}
      {bridge.kind === 'unavailable' && (
        <Banner tone="info" title={BROWSER_PREVIEW_MESSAGE}>
          You can browse simulations and review sessions here. Launching a simulation needs the SurgiFlow desktop application.
        </Banner>
      )}

      <AsyncView state={state} errorTitle="Could not load your dashboard">
        {([sims, sessions]) => {
          const sorted = [...sessions].sort((a, b) => b.startedAt.localeCompare(a.startedAt));
          const recents = recentlyAccessed(sorted);
          const available = sims.filter((s) => s.availability === 'available');
          return (
            <>
              <div className={p.twoCol}>
                <ContinueCard session={sorted[0]} />
                <NextCard sims={sims} sessions={sessions} />
              </div>

              <Card title="Available simulations" actions={<ButtonLink to="/library" variant="ghost" size="small" icon={Library}>Open library</ButtonLink>}>
                {available.length === 0 ? (
                  <EmptyState title="No simulations available to you">Ask your organisation administrator about access.</EmptyState>
                ) : (
                  <ul className={p.list}>
                    {available.map((s) => (
                      <li key={s.id}>
                        <Link to={`/library/${s.id}`}>{s.title}</Link> <span className={p.muted}>v{s.latestVersion} · {s.validation.status}</span>
                      </li>
                    ))}
                  </ul>
                )}
              </Card>

              {recents.length === 0 ? (
                <Card title="Recently accessed">
                  <EmptyState title="Nothing accessed yet">Simulations you run will be listed here.</EmptyState>
                </Card>
              ) : (
                <DataTable
                  caption="Recently accessed"
                  columns={recentColumns}
                  rows={recents}
                  rowKey={(r) => r.simulationId}
                  initialSort={{ key: 'last', dir: 'desc' }}
                />
              )}
            </>
          );
        }}
      </AsyncView>
    </div>
  );
}
