import { useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { Image as ImageIcon, SearchX } from 'lucide-react';
import { useAsync } from '../../app/useAsync';
import { Button, Card, EmptyState, Select, TextField, type SelectOption } from '../../design';
import { api } from '../../services/api';
import type { Availability, Compatibility, SimulationSummary, TrainingLevel } from '../../services/types';
import { AsyncView, PageHeader } from '../shared/AsyncView';
import { AvailabilityBadge, ValidationBadge } from '../shared/badges';
import { AVAILABILITY_LABEL, COMPAT_LABEL, LEVEL_LABEL } from '../shared/labels';
import p from '../shared/page.module.css';

interface Filters {
  q: string;
  region: string;
  category: string;
  level: '' | TrainingLevel;
  compat: '' | Compatibility;
  availability: '' | Availability;
}
const EMPTY: Filters = { q: '', region: '', category: '', level: '', compat: '', availability: '' };

const any = (label: string): SelectOption => ({ value: '', label: `Any ${label}` });
const distinct = (values: string[]): SelectOption[] => [...new Set(values)].sort().map((v) => ({ value: v, label: v }));

// shortcut: filters run client-side over the full catalogue; pass q/region/category/level to GET /simulations once it is paged.
function applyFilters(all: SimulationSummary[], f: Filters) {
  const q = f.q.trim().toLowerCase();
  return all.filter(
    (s) =>
      (!q || `${s.title} ${s.description} ${s.procedureCategory} ${s.anatomicalRegion}`.toLowerCase().includes(q)) &&
      (!f.region || s.anatomicalRegion === f.region) &&
      (!f.category || s.procedureCategory === f.category) &&
      (!f.level || s.trainingLevel === f.level) &&
      (!f.compat || s.compatibility.includes(f.compat)) &&
      (!f.availability || s.availability === f.availability),
  );
}

function SimulationCard({ sim }: { sim: SimulationSummary }) {
  return (
    <Card as="article">
      <div className={p.preview} role="img" aria-label="Preview image not available">
        <ImageIcon size={28} aria-hidden="true" />
      </div>
      <h2 className={p.sectionTitle}>
        <Link to={`/library/${sim.id}`}>{sim.title}</Link>
      </h2>
      <p className={p.muted}>{sim.description}</p>
      <dl className={p.meta}>
        <dt>Version</dt>
        <dd>{sim.latestVersion}</dd>
        <dt>Validation</dt>
        <dd>
          <ValidationBadge validation={sim.validation} />
        </dd>
        <dt>Availability</dt>
        <dd>
          <AvailabilityBadge availability={sim.availability} />
        </dd>
        <dt>Runs on</dt>
        <dd>{sim.compatibility.map((c) => COMPAT_LABEL[c]).join(', ')}</dd>
      </dl>
    </Card>
  );
}

export function LibraryPage() {
  const state = useAsync(() => api.listSimulations({}), []);
  const [f, setF] = useState<Filters>(EMPTY);
  const set = <K extends keyof Filters>(k: K, v: Filters[K]) => setF((prev) => ({ ...prev, [k]: v }));
  const all = useMemo(() => (state.status === 'success' ? state.data : []), [state]);
  const options = useMemo(
    () => ({ regions: distinct(all.map((s) => s.anatomicalRegion)), categories: distinct(all.map((s) => s.procedureCategory)) }),
    [all],
  );
  const dirty = JSON.stringify(f) !== JSON.stringify(EMPTY);

  return (
    <div className={p.page}>
      <PageHeader title="Simulation library" subtitle="Browse simulations available to your organisation." />

      <form className={p.filters} role="search" aria-label="Filter simulations" onSubmit={(e) => e.preventDefault()}>
        <TextField label="Search" type="search" value={f.q} onChange={(e) => set('q', e.target.value)} placeholder="Title or description" />
        <Select label="Anatomical region" value={f.region} onChange={(e) => set('region', e.target.value)} options={[any('region'), ...options.regions]} />
        <Select label="Procedure category" value={f.category} onChange={(e) => set('category', e.target.value)} options={[any('category'), ...options.categories]} />
        <Select
          label="Training level"
          value={f.level}
          onChange={(e) => set('level', e.target.value as Filters['level'])}
          options={[any('level'), ...(Object.keys(LEVEL_LABEL) as TrainingLevel[]).map((k) => ({ value: k, label: LEVEL_LABEL[k] }))]}
        />
        <Select
          label="Compatibility"
          value={f.compat}
          onChange={(e) => set('compat', e.target.value as Filters['compat'])}
          options={[any('device'), ...(Object.keys(COMPAT_LABEL) as Compatibility[]).map((k) => ({ value: k, label: COMPAT_LABEL[k] }))]}
        />
        <Select
          label="Availability"
          value={f.availability}
          onChange={(e) => set('availability', e.target.value as Filters['availability'])}
          options={[any('availability'), ...(Object.keys(AVAILABILITY_LABEL) as Availability[]).map((k) => ({ value: k, label: AVAILABILITY_LABEL[k] }))]}
        />
        <Button onClick={() => setF(EMPTY)} disabled={!dirty}>
          Clear filters
        </Button>
      </form>

      <AsyncView state={state} errorTitle="Could not load the simulation library">
        {(sims) => {
          if (sims.length === 0)
            return <EmptyState title="No simulations in your catalogue">Ask your organisation administrator which simulations are licensed.</EmptyState>;
          const shown = applyFilters(sims, f);
          return (
            <>
              <p className={p.muted} role="status" aria-live="polite">
                {shown.length} of {sims.length} simulations shown
              </p>
              {shown.length === 0 ? (
                <EmptyState icon={SearchX} title="No simulations match these filters" action={<Button onClick={() => setF(EMPTY)}>Clear filters</Button>} />
              ) : (
                <div className={p.grid}>
                  {shown.map((s) => (
                    <SimulationCard key={s.id} sim={s} />
                  ))}
                </div>
              )}
            </>
          );
        }}
      </AsyncView>
    </div>
  );
}
