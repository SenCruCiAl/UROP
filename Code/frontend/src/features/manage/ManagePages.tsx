// Management workspace (/manage). Visible to org_admin / content_manager.
// The backend enforces every admin permission; route and button hiding here is convenience only.
import { useState } from 'react';
import { Pencil, UserCheck, UserX } from 'lucide-react';
import { useAuth } from '../../app/AuthContext';
import { useAsync } from '../../app/useAsync';
import {
  Banner,
  Button,
  Card,
  Checkbox,
  ConfirmDialog,
  DataTable,
  Dialog,
  EmptyState,
  Select,
  StatusBadge,
  TextField,
  useToast,
  type Column,
  type Tone,
} from '../../design';
import { api } from '../../services/api';
import { toError } from '../../services/errors';
import { ALL_ROLES, type AuditEntry, type Availability, type Role, type SimulationDetail, type SimulationSummary, type SystemComponent, type SystemStatus, type UsageStats, type User } from '../../services/types';
import { AsyncView, PageHeader } from '../shared/AsyncView';
import { AvailabilityBadge, ValidationBadge } from '../shared/badges';
import { AVAILABILITY_LABEL, ROLE_LABEL, formatDateTime, formatDuration, formatBytes } from '../shared/labels';
import p from '../shared/page.module.css';

const SYSTEM_TONE: Record<SystemComponent['status'], Tone> = { ok: 'success', degraded: 'warning', down: 'critical' };
const SYSTEM_LABEL: Record<SystemComponent['status'], string> = { ok: 'Operational', degraded: 'Degraded', down: 'Down' };

/* ---------------- Overview: usage statistics + system status ---------------- */

export function ManageOverviewPage() {
  const { hasRole } = useAuth();
  const isAdmin = hasRole('org_admin');
  // GET /admin/usage is org_admin only (contracts section 3); content managers see a note instead of a 403.
  const usage = useAsync<UsageStats | null>(() => (isAdmin ? api.usageStats() : Promise.resolve(null)), [isAdmin]);
  const system = useAsync<SystemStatus | null>(() => (isAdmin ? api.systemStatus() : Promise.resolve(null)), [isAdmin]);

  return (
    <div className={p.page}>
      <PageHeader title="Management overview" />
      <Card title="Usage statistics">
        <AsyncView state={usage} errorTitle="Usage statistics unavailable">
          {(u) => !u ? (
            <p className={p.muted}>Usage statistics are available to organisation admins.</p>
          ) : (
            <>
              <p className={p.muted}>{u.periodLabel}</p>
              <div className={p.stats}>
                {[
                  ['Active users', u.activeUsers ?? '—'],
                  ['Sessions', u.sessions],
                  ['Completed', u.completed],
                  ['Interrupted', u.interrupted],
                  ['Aborted', u.aborted],
                  ['Total time', formatDuration(u.totalDurationMs)],
                ].map(([label, value]) => (
                  <div key={label} className={p.stat}>
                    <span className={p.muted}>{label}</span>
                    <span className={p.statValue}>{value}</span>
                  </div>
                ))}
              </div>
            </>
          )}
        </AsyncView>
      </Card>

      {isAdmin && (
        <Card title="System status" actions={<Button size="small" onClick={system.reload}>Refresh</Button>}>
          <AsyncView state={system} errorTitle="System status unavailable">
            {(st) =>
              st && (
                <>
                  <ul className={p.checks}>
                    {st.components.map((c) => (
                      <li key={c.id} className={p.check}>
                        <StatusBadge tone={SYSTEM_TONE[c.status]} label={SYSTEM_LABEL[c.status]} />
                        <div className={p.checkBody}>
                          <strong>{c.label}</strong>
                          <p className={p.muted}>{c.detail}</p>
                        </div>
                      </li>
                    ))}
                  </ul>
                  <p className={`${p.muted} ${p.small}`}>Checked {formatDateTime(st.checkedAt)}</p>
                </>
              )
            }
          </AsyncView>
        </Card>
      )}
    </div>
  );
}

/* ---------------- Users ---------------- */

function RolesDialog({ user, onClose, onSaved }: { user: User; onClose: () => void; onSaved: () => void }) {
  const toast = useToast();
  const [roles, setRoles] = useState<Role[]>(user.roles);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const save = async () => {
    if (roles.length === 0) {
      setError('Select at least one role.');
      return;
    }
    setBusy(true);
    setError(null);
    try {
      await api.updateUser(user.id, { roles });
      toast.push({ tone: 'success', message: `Roles updated for ${user.name}.` });
      onSaved();
    } catch (e) {
      setError(toError(e).message);
      setBusy(false);
    }
  };

  return (
    <Dialog
      open
      title={`Roles for ${user.name}`}
      onClose={onClose}
      actions={
        <>
          <Button onClick={onClose} disabled={busy}>
            Cancel
          </Button>
          <Button variant="primary" onClick={() => void save()} disabled={busy}>
            {busy ? 'Saving…' : 'Save roles'}
          </Button>
        </>
      }
    >
      <fieldset style={{ border: 0, padding: 0, margin: 0, display: 'flex', flexDirection: 'column', gap: 8 }}>
        <legend className="visually-hidden">Roles</legend>
        {error && (
          <Banner tone="critical" title="Roles not saved">
            {error}
          </Banner>
        )}
        {ALL_ROLES.map((r) => (
          <Checkbox
            key={r}
            label={ROLE_LABEL[r]}
            checked={roles.includes(r)}
            onChange={(e) => setRoles((prev) => (e.target.checked ? [...prev, r] : prev.filter((x) => x !== r)))}
          />
        ))}
      </fieldset>
    </Dialog>
  );
}

export function ManageUsersPage() {
  const toast = useToast();
  const state = useAsync(() => api.listUsers(), []);
  const [editing, setEditing] = useState<User | null>(null);
  const [toggling, setToggling] = useState<User | null>(null);
  const [busy, setBusy] = useState(false);

  const toggleStatus = async () => {
    if (!toggling) return;
    setBusy(true);
    const next = toggling.status === 'active' ? 'suspended' : 'active';
    try {
      await api.updateUser(toggling.id, { status: next });
      toast.push({ tone: 'success', message: `${toggling.name} is now ${next}.` });
      setToggling(null);
      state.reload();
    } catch (e) {
      toast.push({ tone: 'critical', message: toError(e).message });
    } finally {
      setBusy(false);
    }
  };

  const columns: Column<User>[] = [
    { key: 'name', header: 'Name', render: (u) => u.name, sortValue: (u) => u.name },
    { key: 'email', header: 'Email', render: (u) => u.email, sortValue: (u) => u.email },
    { key: 'roles', header: 'Roles', render: (u) => u.roles.map((r) => ROLE_LABEL[r]).join(', ') },
    {
      key: 'status',
      header: 'Status',
      render: (u) => (u.status === 'active' ? <StatusBadge tone="success" icon={UserCheck} label="Active" /> : <StatusBadge tone="critical" icon={UserX} label="Suspended" />),
      sortValue: (u) => u.status,
    },
    { key: 'last', header: 'Last active', render: (u) => formatDateTime(u.lastActiveAt), sortValue: (u) => u.lastActiveAt ?? '' },
    {
      key: 'actions',
      header: 'Actions',
      render: (u) => (
        <div className={p.row}>
          <Button size="small" icon={Pencil} onClick={() => setEditing(u)}>
            Roles<span className="visually-hidden"> for {u.name}</span>
          </Button>
          <Button size="small" variant={u.status === 'active' ? 'ghost' : 'secondary'} onClick={() => setToggling(u)}>
            {u.status === 'active' ? 'Suspend' : 'Reactivate'}
            <span className="visually-hidden"> {u.name}</span>
          </Button>
        </div>
      ),
    },
  ];

  return (
    <div className={p.page}>
      <PageHeader title="Users" />
      <AsyncView state={state} errorTitle="Could not load users">
        {(users) =>
          users.length === 0 ? (
            <EmptyState title="No users in this organisation" />
          ) : (
            <DataTable caption={`${users.length} users`} columns={columns} rows={users} rowKey={(u) => u.id} initialSort={{ key: 'name', dir: 'asc' }} />
          )
        }
      </AsyncView>
      {editing && (
        <RolesDialog
          user={editing}
          onClose={() => setEditing(null)}
          onSaved={() => {
            setEditing(null);
            state.reload();
          }}
        />
      )}
      <ConfirmDialog
        open={toggling !== null}
        title={toggling?.status === 'active' ? 'Suspend user?' : 'Reactivate user?'}
        message={
          <p>
            {toggling?.status === 'active'
              ? `${toggling.name} will be signed out and unable to sign in until reactivated.`
              : `${toggling?.name ?? ''} will be able to sign in again.`}
          </p>
        }
        confirmLabel={toggling?.status === 'active' ? 'Suspend' : 'Reactivate'}
        tone={toggling?.status === 'active' ? 'danger' : 'primary'}
        busy={busy}
        onCancel={() => setToggling(null)}
        onConfirm={() => void toggleStatus()}
      />
    </div>
  );
}

/* ---------------- Organisation ---------------- */

export function ManageOrganisationPage() {
  const { user } = useAuth();
  const users = useAsync(() => api.listUsers(), []);
  return (
    <div className={p.page}>
      <PageHeader title="Organisation" />
      <Card title="Details">
        <dl className={p.meta}>
          <dt>Name</dt>
          <dd>{user?.organisation.name}</dd>
          <dt>Identifier</dt>
          <dd className="mono">{user?.organisation.id}</dd>
          <dt>Members</dt>
          <dd>
            <AsyncView state={users} skeletonRows={1}>
              {(u) => `${u.filter((x) => x.status === 'active').length} active, ${u.filter((x) => x.status === 'suspended').length} suspended`}
            </AsyncView>
          </dd>
        </dl>
        <p className={`${p.muted} ${p.small}`}>Editing organisation details needs a backend endpoint that is not yet in the API contract.</p>
      </Card>
    </div>
  );
}

/* ---------------- Access permissions ---------------- */

const PERMISSIONS: { label: string; roles: Role[] }[] = [
  { label: 'Browse catalogue and run available simulations', roles: ['trainee', 'instructor', 'content_manager', 'org_admin'] },
  { label: 'Review own sessions and reports', roles: ['trainee', 'instructor', 'content_manager', 'org_admin'] },
  { label: 'Manage simulation availability and content versions', roles: ['content_manager', 'org_admin'] },
  { label: 'View usage statistics', roles: ['org_admin'] },
  { label: 'Manage users and roles', roles: ['org_admin'] },
  { label: 'View audit log and system status', roles: ['org_admin'] },
];

export function ManagePermissionsPage() {
  const columns: Column<(typeof PERMISSIONS)[number]>[] = [
    { key: 'perm', header: 'Permission', render: (r) => r.label },
    ...ALL_ROLES.map((role) => ({
      key: role,
      header: ROLE_LABEL[role],
      render: (r: (typeof PERMISSIONS)[number]) =>
        r.roles.includes(role) ? <StatusBadge tone="success" label="Allowed" /> : <StatusBadge tone="neutral" label="Not allowed" />,
    })),
  ];
  return (
    <div className={p.page}>
      <PageHeader title="Access permissions" subtitle="What each role can do. Assign roles on the Users page." />
      <Banner tone="info" title="Enforced by the server">
        Permissions are checked by the SurgiFlow backend on every request. This table describes them; it does not change them.
      </Banner>
      <DataTable caption="Role permissions" columns={columns} rows={PERMISSIONS} rowKey={(r) => r.label} />
    </div>
  );
}

/* ---------------- Simulation availability ---------------- */

export function ManageAvailabilityPage() {
  const toast = useToast();
  const state = useAsync(() => api.listSimulations({}), []);
  const [saving, setSaving] = useState<string | null>(null);

  const change = async (sim: SimulationSummary, availability: Availability) => {
    setSaving(sim.id);
    try {
      await api.setAvailability(sim.id, availability);
      toast.push({ tone: 'success', message: `${sim.title} is now ${AVAILABILITY_LABEL[availability].toLowerCase()}.` });
      state.reload();
    } catch (e) {
      toast.push({ tone: 'critical', message: toError(e).message });
    } finally {
      setSaving(null);
    }
  };

  const columns: Column<SimulationSummary>[] = [
    { key: 'title', header: 'Simulation', render: (s) => s.title, sortValue: (s) => s.title },
    { key: 'current', header: 'Current', render: (s) => <AvailabilityBadge availability={s.availability} />, sortValue: (s) => s.availability },
    {
      key: 'set',
      header: 'Change availability',
      render: (s) => (
        <Select
          label={`Availability for ${s.title}`}
          className="visually-hidden-label"
          value={s.availability}
          disabled={saving === s.id}
          onChange={(e) => void change(s, e.target.value as Availability)}
          options={(Object.keys(AVAILABILITY_LABEL) as Availability[]).map((a) => ({ value: a, label: AVAILABILITY_LABEL[a] }))}
        />
      ),
    },
  ];

  return (
    <div className={p.page}>
      <PageHeader title="Simulation availability" subtitle="Control which simulations your organisation can start." />
      <AsyncView state={state} errorTitle="Could not load simulations">
        {(sims) =>
          sims.length === 0 ? (
            <EmptyState title="No simulations in the catalogue" />
          ) : (
            <DataTable caption="Simulations" columns={columns} rows={sims} rowKey={(s) => s.id} />
          )
        }
      </AsyncView>
    </div>
  );
}

/* ---------------- Content versions ---------------- */

export function ManageContentPage() {
  const state = useAsync(async (): Promise<SimulationDetail[]> => {
    const list = await api.listSimulations({});
    return Promise.all(list.map((s) => api.getSimulation(s.id)));
  }, []);

  return (
    <div className={p.page}>
      <PageHeader title="Content versions" subtitle="Published versions and their validation status, shown verbatim." />
      <Banner tone="info" title="Publishing happens in the content pipeline">
        New versions are built and signed by the package pipeline. Publishing from this screen needs an endpoint that is not yet in the API contract.
      </Banner>
      <AsyncView state={state} errorTitle="Could not load content versions">
        {(sims) =>
          sims.length === 0 ? (
            <EmptyState title="No content published" />
          ) : (
            sims.map((sim) => (
              <DataTable
                key={sim.id}
                caption={sim.title}
                rows={sim.versions}
                rowKey={(v) => v.version}
                columns={[
                  { key: 'version', header: 'Version', render: (v) => v.version, sortValue: (v) => v.version },
                  { key: 'released', header: 'Released', render: (v) => formatDateTime(v.releasedAt), sortValue: (v) => v.releasedAt },
                  { key: 'validation', header: 'Validation', render: (v) => <ValidationBadge validation={v.validation} /> },
                  { key: 'runtime', header: 'Min runtime', render: (v) => v.minRuntime },
                  { key: 'size', header: 'Size', render: (v) => formatBytes(v.sizeBytes) },
                  { key: 'latest', header: 'Latest', render: (v) => (v.version === sim.latestVersion ? 'Yes' : 'No') },
                ]}
              />
            ))
          )
        }
      </AsyncView>
    </div>
  );
}

/* ---------------- Audit log ---------------- */

export function ManageAuditPage() {
  const state = useAsync(() => api.listAudit(), []);
  const [q, setQ] = useState('');
  const columns: Column<AuditEntry>[] = [
    { key: 'at', header: 'Time', render: (a) => formatDateTime(a.at), sortValue: (a) => a.at },
    { key: 'actor', header: 'Actor', render: (a) => a.actor, sortValue: (a) => a.actor },
    { key: 'action', header: 'Action', render: (a) => <code>{a.action}</code>, sortValue: (a) => a.action },
    { key: 'target', header: 'Target', render: (a) => a.target },
  ];
  return (
    <div className={p.page}>
      <PageHeader title="Audit log" />
      <div className={p.filters}>
        <TextField label="Filter" type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Actor, action or target" />
      </div>
      <AsyncView state={state} errorTitle="Could not load the audit log">
        {(entries) => {
          if (entries.length === 0) return <EmptyState title="No audit entries" />;
          const needle = q.trim().toLowerCase();
          const rows = needle ? entries.filter((a) => `${a.actor} ${a.action} ${a.target}`.toLowerCase().includes(needle)) : entries;
          return rows.length === 0 ? (
            <EmptyState title="No entries match this filter" />
          ) : (
            <DataTable caption={`${rows.length} entries`} columns={columns} rows={rows} rowKey={(a) => a.id} initialSort={{ key: 'at', dir: 'desc' }} />
          );
        }}
      </AsyncView>
    </div>
  );
}
