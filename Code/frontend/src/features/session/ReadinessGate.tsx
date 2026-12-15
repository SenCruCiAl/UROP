import { Play } from 'lucide-react';
import { Button, StatusBadge, type Tone } from '../../design';
import type { ReadinessCheck, ReadinessStatus } from '../../services/bridge';
import p from '../shared/page.module.css';

const TONE: Record<ReadinessStatus, Tone> = { pass: 'success', warn: 'warning', fail: 'critical' };
const LABEL: Record<ReadinessStatus, string> = { pass: 'Pass', warn: 'Warning', fail: 'Fail' };

/** Start is enabled only when no check failed and nothing else blocks launch. Reasons are always listed. */
export function ReadinessGate({
  checks,
  onStart,
  starting = false,
  blockedReasons = [],
}: {
  checks: ReadinessCheck[];
  onStart: () => void;
  starting?: boolean;
  blockedReasons?: string[];
}) {
  const reasons = [...checks.filter((c) => c.status === 'fail').map((c) => `${c.label}: ${c.detail}`), ...blockedReasons];
  if (checks.length === 0) reasons.push('No readiness checks were reported.');
  const blocked = reasons.length > 0;

  return (
    <div className={p.stack}>
      <ul className={p.checks} aria-label="Readiness checks">
        {checks.map((c) => (
          <li key={c.id} className={p.check}>
            <StatusBadge tone={TONE[c.status]} label={LABEL[c.status]} />
            <div className={p.checkBody}>
              <strong>{c.label}</strong>
              <p className={p.muted}>{c.detail}</p>
            </div>
          </li>
        ))}
      </ul>

      {blocked && (
        <div id="start-blocked-reasons" role="status">
          <p>
            <strong>Start is unavailable because:</strong>
          </p>
          <ul className={p.list}>
            {reasons.map((r) => (
              <li key={r}>{r}</li>
            ))}
          </ul>
        </div>
      )}

      <div>
        <Button
          variant="primary"
          icon={Play}
          onClick={onStart}
          disabled={blocked || starting}
          aria-describedby={blocked ? 'start-blocked-reasons' : undefined}
          aria-busy={starting}
        >
          {starting ? 'Starting…' : 'Start session'}
        </Button>
      </div>
    </div>
  );
}
