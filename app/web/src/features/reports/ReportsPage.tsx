import { useAsync } from '../../app/useAsync';
import { Banner, Card, DataTable, EmptyState, type Column } from '../../design';
import { api } from '../../services/api';
import type { SessionSummary } from '../../services/types';
import { AsyncView, PageHeader } from '../shared/AsyncView';
import { formatDuration } from '../shared/labels';
import p from '../shared/page.module.css';

interface PerSim {
  simulationId: string;
  title: string;
  sessions: number;
  completed: number;
  interrupted: number;
  aborted: number;
  totalMs: number;
}

function aggregate(sessions: SessionSummary[]): PerSim[] {
  const map = new Map<string, PerSim>();
  for (const s of sessions) {
    const r = map.get(s.simulationId) ?? { simulationId: s.simulationId, title: s.simulationTitle, sessions: 0, completed: 0, interrupted: 0, aborted: 0, totalMs: 0 };
    r.sessions += 1;
    if (s.status === 'completed') r.completed += 1;
    if (s.status === 'interrupted') r.interrupted += 1;
    if (s.status === 'aborted') r.aborted += 1;
    r.totalMs += s.durationMs ?? 0;
    map.set(s.simulationId, r);
  }
  return [...map.values()];
}

const columns: Column<PerSim>[] = [
  { key: 'title', header: 'Simulation', render: (r) => r.title, sortValue: (r) => r.title },
  { key: 'sessions', header: 'Sessions', render: (r) => r.sessions, sortValue: (r) => r.sessions },
  { key: 'completed', header: 'Completed', render: (r) => r.completed, sortValue: (r) => r.completed },
  { key: 'interrupted', header: 'Interrupted', render: (r) => r.interrupted, sortValue: (r) => r.interrupted },
  { key: 'aborted', header: 'Aborted', render: (r) => r.aborted, sortValue: (r) => r.aborted },
  { key: 'time', header: 'Total time', render: (r) => formatDuration(r.totalMs), sortValue: (r) => r.totalMs },
];

function Stat({ label, value }: { label: string; value: string | number }) {
  return (
    <Card as="div">
      <div className={p.stat}>
        <span className={p.muted}>{label}</span>
        <span className={p.statValue}>{value}</span>
      </div>
    </Card>
  );
}

export function ReportsPage() {
  const state = useAsync(() => api.listSessions(), []);
  return (
    <div className={p.page}>
      <PageHeader title="Reports" subtitle="Totals from your own recorded sessions." />
      <Banner tone="info" title="Activity totals only">
        These figures count recorded sessions and time. They are not scores and do not indicate competence.
      </Banner>
      <AsyncView state={state} errorTitle="Could not load your reports">
        {(sessions) => {
          if (sessions.length === 0) return <EmptyState title="No recorded sessions yet">Reports appear once you have completed or ended a session.</EmptyState>;
          const by = (st: SessionSummary['status']) => sessions.filter((s) => s.status === st).length;
          const ended = sessions.filter((s) => s.durationMs !== null);
          const total = ended.reduce((n, s) => n + (s.durationMs ?? 0), 0);
          return (
            <>
              <section aria-label="Totals" className={p.stats}>
                <Stat label="Sessions" value={sessions.length} />
                <Stat label="Completed" value={by('completed')} />
                <Stat label="Interrupted" value={by('interrupted')} />
                <Stat label="Aborted" value={by('aborted')} />
                <Stat label="Total time" value={formatDuration(total)} />
                <Stat label="Average session" value={ended.length ? formatDuration(total / ended.length) : '—'} />
              </section>
              <DataTable caption="By simulation" columns={columns} rows={aggregate(sessions)} rowKey={(r) => r.simulationId} initialSort={{ key: 'sessions', dir: 'desc' }} />
            </>
          );
        }}
      </AsyncView>
    </div>
  );
}
