import { Eye, FilePen } from 'lucide-react';
import { Card, StatusBadge } from '../../design';
import type { ProcedureSummary, ValidationStatus } from '../../services/types';
import { ValidationBadge } from '../shared/badges';
import p from '../shared/page.module.css';

/** Procedure review status, icon + text. Only clinician-reviewed drops the "not clinically reviewed" wording. */
export function ProcedureStatusBadge({ status }: { status: ValidationStatus }) {
  if (status === 'draft') return <StatusBadge tone="warning" icon={FilePen} label="Draft — not clinically reviewed" />;
  if (status === 'internal-review') return <StatusBadge tone="info" icon={Eye} label="Internal review — not clinically reviewed" />;
  return <ValidationBadge validation={{ status }} />;
}

/** Steps as an ordered list; used on the details page and the session prep page. */
export function ProcedureSteps({ procedure }: { procedure: ProcedureSummary }) {
  return (
    <ol className={p.list} aria-label="Procedure steps">
      {procedure.steps.map((s) => (
        <li key={s.id}>
          <strong>{s.title}</strong>: {s.goal}
        </li>
      ))}
    </ol>
  );
}

export function ProcedureOverview({ procedure }: { procedure: ProcedureSummary }) {
  return (
    <div className={p.stack}>
      <div>
        <ProcedureStatusBadge status={procedure.validationStatus} />
      </div>
      {procedure.disclaimer && <p>{procedure.disclaimer}</p>}
      <div className={p.twoCol}>
        <Card title="Steps" headingLevel={3}>
          <ProcedureSteps procedure={procedure} />
        </Card>
        <div className={p.stack}>
          <Card title="Instruments" headingLevel={3}>
            <ul className={p.list}>{procedure.instruments.map((i) => <li key={i.id}>{i.name}</li>)}</ul>
          </Card>
          <Card title="Metrics recorded" headingLevel={3}>
            <ul className={p.list}>{procedure.metrics.map((m) => <li key={m.id}>{`${m.name} (${m.unit})`}</li>)}</ul>
            <p className={`${p.muted} ${p.small}`}>Descriptive measurements only. They do not assess clinical competence.</p>
          </Card>
          <Card title="Errors detected" headingLevel={3}>
            {procedure.errors.length === 0 ? <p className={p.muted}>None defined.</p> : (
              <ul className={p.list}>{procedure.errors.map((e) => <li key={e.id}>{e.name}</li>)}</ul>
            )}
          </Card>
        </div>
      </div>
    </div>
  );
}
