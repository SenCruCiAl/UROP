// Small presentational components: Card, Banner, ProgressBar, EmptyState, ErrorState, Skeleton.
import type { ReactNode } from 'react';
import { CircleX, Inbox, type LucideIcon } from 'lucide-react';
import { Button } from './Button';
import { TONE_ICON, type Tone } from './StatusBadge';
import s from './design.module.css';

export function Card({
  title,
  headingLevel = 2,
  actions,
  children,
  className,
  as: As = 'section',
}: {
  title?: ReactNode;
  headingLevel?: 2 | 3;
  actions?: ReactNode;
  children: ReactNode;
  className?: string;
  as?: 'section' | 'article' | 'div';
}) {
  const H = headingLevel === 2 ? 'h2' : 'h3';
  return (
    <As className={[s.card, className ?? ''].join(' ')}>
      {(title || actions) && (
        <div className={s.cardHeader}>
          {title && <H className={s.cardTitle}>{title}</H>}
          {actions}
        </div>
      )}
      {children}
    </As>
  );
}

export function Banner({
  tone,
  title,
  children,
  action,
}: {
  tone: Exclude<Tone, 'neutral'>;
  title: string;
  children?: ReactNode;
  action?: ReactNode;
}) {
  const Icon = TONE_ICON[tone];
  return (
    <div className={`${s.banner} ${s[`tone-${tone}`]}`} role={tone === 'critical' ? 'alert' : 'status'}>
      <Icon className={s.bannerIcon} size={18} aria-hidden="true" />
      <div className={s.bannerBody}>
        <span className={s.bannerTitle}>{title}</span>
        {children && <div>{children}</div>}
      </div>
      {action}
    </div>
  );
}

/** value 0..1, or null for indeterminate. */
export function ProgressBar({ label, value, detail }: { label: string; value: number | null; detail?: string }) {
  const pct = value === null ? undefined : Math.round(Math.max(0, Math.min(1, value)) * 100);
  return (
    <div className={s.progress}>
      <div
        role="progressbar"
        aria-label={label}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={pct}
        aria-valuetext={detail}
        className={s.progressTrack}
      >
        <div
          className={[s.progressFill, pct === undefined ? s.progressIndeterminate : ''].join(' ')}
          style={pct === undefined ? undefined : { width: `${pct}%` }}
        />
      </div>
      {detail && <span className={s.hint}>{detail}</span>}
    </div>
  );
}

export function EmptyState({
  title,
  children,
  icon: Icon = Inbox,
  action,
}: {
  title: string;
  children?: ReactNode;
  icon?: LucideIcon;
  action?: ReactNode;
}) {
  return (
    <div className={s.state}>
      <Icon size={32} aria-hidden="true" />
      <h2 className={s.stateTitle}>{title}</h2>
      {children && <div>{children}</div>}
      {action}
    </div>
  );
}

export function ErrorState({ title = 'Something went wrong', error, onRetry }: { title?: string; error: Error; onRetry?: () => void }) {
  return (
    <div className={s.state} role="alert">
      <CircleX size={32} aria-hidden="true" color="var(--sf-color-critical)" />
      <h2 className={s.stateTitle}>{title}</h2>
      <p>{error.message}</p>
      {onRetry && <Button onClick={onRetry}>Try again</Button>}
    </div>
  );
}

export function Skeleton({ height = 16, width = '100%', count = 1 }: { height?: number; width?: number | string; count?: number }) {
  return (
    <div aria-busy="true" aria-live="polite" style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
      <span className="visually-hidden">Loading</span>
      {Array.from({ length: count }, (_, i) => (
        <span key={i} className={s.skeleton} style={{ height, width }} />
      ))}
    </div>
  );
}
