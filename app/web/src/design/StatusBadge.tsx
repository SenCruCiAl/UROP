import { CircleCheck, CircleDashed, CircleX, Info, TriangleAlert, type LucideIcon } from 'lucide-react';
import s from './design.module.css';

export type Tone = 'success' | 'warning' | 'critical' | 'info' | 'neutral';

export const TONE_ICON: Record<Tone, LucideIcon> = {
  success: CircleCheck,
  warning: TriangleAlert,
  critical: CircleX,
  info: Info,
  neutral: CircleDashed,
};

/** Status is always icon + text, never colour alone. */
export function StatusBadge({ tone, label, icon }: { tone: Tone; label: string; icon?: LucideIcon }) {
  const Icon = icon ?? TONE_ICON[tone];
  return (
    <span className={`${s.badge} ${s[`tone-${tone}`]}`}>
      <Icon size={14} aria-hidden="true" data-testid="status-icon" />
      <span>{label}</span>
    </span>
  );
}
