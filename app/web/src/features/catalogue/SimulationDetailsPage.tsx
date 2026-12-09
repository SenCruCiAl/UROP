import { useState } from 'react';
import { useParams } from 'react-router-dom';
import { ArrowLeft, MonitorSmartphone, Play } from 'lucide-react';
import { MOBILE_QUERY, useAsync, useMediaQuery } from '../../app/useAsync';
import { Banner, ButtonLink, Card, DataTable, EmptyState, Tabs, type Column } from '../../design';
import { api } from '../../services/api';
import type { RequiredAsset, SimulationDetail, SimulationVersion } from '../../services/types';
import { AsyncView, PageHeader } from '../shared/AsyncView';
import { AvailabilityBadge, ValidationBadge } from '../shared/badges';
import { COMPAT_LABEL, formatBytes, formatDateTime, levelLabel } from '../shared/labels';
import { PackageInstaller } from './PackageInstaller';
import { ProcedureOverview, ProcedureStatusBadge } from './ProcedurePanel';
import p from '../shared/page.module.css';

const assetColumns: Column<RequiredAsset>[] = [
  { key: 'path', header: 'File', render: (a) => <code>{a.path}</code>, sortValue: (a) => a.path },
  { key: 'kind', header: 'Kind', render: (a) => a.kind, sortValue: (a) => a.kind },
  { key: 'size', header: 'Size', render: (a) => formatBytes(a.sizeBytes), sortValue: (a) => a.sizeBytes },
];

const versionColumns: Column<SimulationVersion>[] = [
  { key: 'version', header: 'Version', render: (v) => v.version, sortValue: (v) => v.version },
  { key: 'released', header: 'Released', render: (v) => formatDateTime(v.releasedAt), sortValue: (v) => v.releasedAt },
  { key: 'validation', header: 'Validation', render: (v) => <ValidationBadge validation={v.validation} /> },
  { key: 'runtime', header: 'Minimum runtime', render: (v) => v.minRuntime },
  { key: 'size', header: 'Size', render: (v) => formatBytes(v.sizeBytes), sortValue: (v) => v.sizeBytes },
  { key: 'notes', header: 'Changes', render: (v) => v.changelog },
];

/** Mobile is reduced scope: simulations launch on desktop or a supported tablet only. */
export function UseDesktopNotice() {
  return (
    <Banner tone="info" title="Use a desktop or supported tablet to start simulations">
      Simulation launch is not available on phones. You can still review sessions and reports here.
    </Banner>
  );
}

function StartArea({ sim }: { sim: SimulationDetail }) {
  const mobile = useMediaQuery(MOBILE_QUERY);
  if (mobile) return <UseDesktopNotice />;
  if (sim.availability !== 'available')
    return (
      <Banner tone="warning" title="This simulation cannot be started">
        Its availability for your organisation is “{sim.availability}”.
      </Banner>
    );
  return (
    <div className={p.stack}>
      <ButtonLink to={`/library/${sim.id}/prepare`} variant="primary" icon={Play}>
        Start simulation
      </ButtonLink>
      <p className={`${p.muted} ${p.small}`}>A readiness check runs first. Nothing launches until every check passes.</p>
    </div>
  );
}

function Overview({ sim }: { sim: SimulationDetail }) {
  const v = sim.versions.find((x) => x.version === sim.latestVersion);
  return (
    <div className={p.twoCol}>
      <div className={p.stack}>
        <Card title="Coverage" headingLevel={3}>
          <ul className={p.list}>{sim.coverage.map((c) => <li key={c}>{c}</li>)}</ul>
        </Card>
        <Card title="Safety and training limitations" headingLevel={3}>
          <ul className={p.list}>{sim.limitations.map((c) => <li key={c}>{c}</li>)}</ul>
        </Card>
      </div>
      <div className={p.stack}>
        <Card title="Requirements" headingLevel={3}>
          <dl className={p.meta}>
            <dt>Hardware</dt>
            <dd>
              <ul className={p.list}>{sim.hardware.map((h) => <li key={h}>{h}</li>)}</ul>
            </dd>
            <dt>Interaction</dt>
            <dd>
              <ul className={p.list}>{sim.interactionModes.map((h) => <li key={h}>{h}</li>)}</ul>
            </dd>
            <dt>Runs on</dt>
            <dd>{sim.compatibility.map((c) => COMPAT_LABEL[c]).join(', ')}</dd>
            <dt>Estimated duration</dt>
            <dd>{sim.estimatedMinutes === null ? 'Not yet estimated' : `About ${sim.estimatedMinutes} min`}</dd>
          </dl>
        </Card>
        <Card title="Version and validation" headingLevel={3}>
          <dl className={p.meta}>
            <dt>Version</dt>
            <dd>{sim.latestVersion}</dd>
            <dt>Status</dt>
            <dd>
              <ValidationBadge validation={sim.validation} />
            </dd>
            {sim.validation.notes && (
              <>
                <dt>Notes</dt>
                <dd>{sim.validation.notes}</dd>
              </>
            )}
            {v && (
              <>
                <dt>Minimum runtime</dt>
                <dd>{v.minRuntime}</dd>
              </>
            )}
          </dl>
        </Card>
      </div>
    </div>
  );
}

export function SimulationDetailsPage() {
  const { id = '' } = useParams();
  const state = useAsync(() => api.getSimulation(id), [id]);
  const [tab, setTab] = useState('overview');

  return (
    <div className={p.page}>
      <div>
        <ButtonLink to="/library" variant="ghost" size="small" icon={ArrowLeft}>
          Simulation library
        </ButtonLink>
      </div>
      <AsyncView state={state} errorTitle="Could not load this simulation">
        {(sim) => (
          <>
            <PageHeader
              title={sim.title}
              subtitle={`${sim.anatomicalRegion} · ${sim.procedureCategory} · ${levelLabel(sim.trainingLevel)}`}
              actions={
                <>
                  {sim.procedure && <ProcedureStatusBadge status={sim.procedure.validationStatus} />}
                  <AvailabilityBadge availability={sim.availability} />
                </>
              }
            />
            <p>{sim.description}</p>
            {sim.validation.status !== 'clinician-reviewed' && (
              <Banner tone="warning" title={`Validation status: ${sim.validation.status}`}>
                This content has not been reviewed by clinicians. Use it for workflow familiarisation only.
              </Banner>
            )}
            <Card title="Start">
              <StartArea sim={sim} />
            </Card>
            <Tabs
              label="Simulation information"
              value={tab}
              onChange={setTab}
              items={[
                { id: 'overview', label: 'Overview', content: <Overview sim={sim} /> },
                ...(sim.procedure ? [{ id: 'procedure', label: 'Procedure', content: <ProcedureOverview procedure={sim.procedure} /> }] : []),
                {
                  id: 'assets',
                  label: 'Required assets',
                  content: (
                    <div className={p.stack}>
                      <PackageInstaller simulationId={sim.id} version={sim.latestVersion} />
                      {sim.assets.length === 0 ? (
                        <EmptyState icon={MonitorSmartphone} title="No assets listed">This entry has no package content.</EmptyState>
                      ) : (
                        <DataTable caption={`Package files for version ${sim.latestVersion}`} columns={assetColumns} rows={sim.assets} rowKey={(a) => a.path} />
                      )}
                    </div>
                  ),
                },
                {
                  id: 'versions',
                  label: 'Versions',
                  content: <DataTable caption="Released versions" columns={versionColumns} rows={sim.versions} rowKey={(v) => v.version} />,
                },
              ]}
            />
          </>
        )}
      </AsyncView>
    </div>
  );
}
