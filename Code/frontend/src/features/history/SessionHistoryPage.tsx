import { useState } from 'react';
import { Link } from 'react-router-dom';
import { Search } from 'lucide-react';
import { useAsync } from '../../app/useAsync';
import { ButtonLink, DataTable, EmptyState, Select, type Column } from '../../design';
import { api } from '../../services/api';
import type { SessionStatus, SessionSummary } from '../../services/types';
import { AsyncView, PageHeader } from '../shared/AsyncView';
import { SessionStatusBadge } from '../shared/badges';
import { SESSION_STATUS_LABEL, formatDateTime, formatDuration } from '../shared/labels';
import p from '../shared/page.module.css';

const columns: Column<SessionSummary>[] = [
  { key: 'started', header: 'Started', render: (r) => formatDateTime(r.startedAt), sortValue: (r) => r.startedAt },
  {
    key: 'sim',
    header: 'Simulation',
    render: (r) => (
      <>
        {r.simulationTitle} <span className={p.muted}>v{r.version}</span>
      </>
    ),
    sortValue: (r) => r.simulationTitle,
  },
  { key: 'status', header: 'Status', render: (r) => <SessionStatusBadge status={r.status} />, sortValue: (r) => r.status },
  { key: 'duration', header: 'Duration', render: (r) => formatDuration(r.durationMs), sortValue: (r) => r.durationMs ?? -1 },
  {
    key: 'open',
    header: 'Details',
    render: (r) =>
      r.status === 'in_progress' ? (
        <Link to={`/session/${r.id}/active`}>Return to session {r.id}</Link>
      ) : (
        <Link to={`/sessions/${r.id}`}>Review {r.id}</Link>
      ),
  },
];

const STATUS_OPTIONS = [
  { value: '', label: 'All statuses' },
  ...(['completed', 'interrupted', 'aborted', 'in_progress'] as SessionStatus[]).map((v) => ({ value: v, label: SESSION_STATUS_LABEL[v] })),
];

export function SessionHistoryPage() {
  const state = useAsync(() => api.listSessions(), []);
  const [status, setStatus] = useState<'' | SessionStatus>('');

  return (
    <div className={p.page}>
      <PageHeader title="Session history" subtitle="Your recorded simulation sessions." />
      <div className={p.filters}>
        <Select label="Status" value={status} onChange={(e) => setStatus(e.target.value as '' | SessionStatus)} options={STATUS_OPTIONS} />
      </div>
      <AsyncView state={state} errorTitle="Could not load your sessions">
        {(sessions) => {
          if (sessions.length === 0)
            return (
              <EmptyState title="No sessions yet" action={<ButtonLink to="/library" variant="primary" icon={Search}>Browse simulations</ButtonLink>}>
                <p>Sessions appear here after you start a simulation.</p>
              </EmptyState>
            );
          const rows = status ? sessions.filter((x) => x.status === status) : sessions;
          return rows.length === 0 ? (
            <EmptyState title={`No ${SESSION_STATUS_LABEL[status as SessionStatus].toLowerCase()} sessions`} />
          ) : (
            <DataTable caption={`${rows.length} sessions`} columns={columns} rows={rows} rowKey={(r) => r.id} initialSort={{ key: 'started', dir: 'desc' }} />
          );
        }}
      </AsyncView>
    </div>
  );
}
