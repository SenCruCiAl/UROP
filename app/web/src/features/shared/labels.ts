import type { Availability, Compatibility, Role, SessionStatus, TrainingLevel } from '../../services/types';

export const ROLE_LABEL: Record<Role, string> = {
  trainee: 'Trainee',
  instructor: 'Instructor',
  content_manager: 'Content manager',
  org_admin: 'Organisation admin',
};

export const LEVEL_LABEL: Record<TrainingLevel, string> = {
  foundation: 'Foundation',
  intermediate: 'Intermediate',
  advanced: 'Advanced',
};

/** Unknown or missing levels (backend `level` is free text) read "Not specified", never "undefined". */
export const levelLabel = (level: string | null | undefined): string =>
  level && Object.hasOwn(LEVEL_LABEL, level) ? LEVEL_LABEL[level as TrainingLevel] : 'Not specified';

export const COMPAT_LABEL: Record<Compatibility, string> = {
  desktop: 'Desktop',
  tablet: 'Tablet',
  headset: 'Headset',
};

export const AVAILABILITY_LABEL: Record<Availability, string> = {
  available: 'Available',
  restricted: 'Restricted',
  unavailable: 'Unavailable',
};

export const SESSION_STATUS_LABEL: Record<SessionStatus, string> = {
  created: 'Created',
  in_progress: 'In progress',
  completed: 'Completed',
  interrupted: 'Interrupted',
  aborted: 'Aborted',
};

export function formatDuration(ms: number | null): string {
  if (ms === null) return '—';
  const total = Math.round(ms / 1000);
  const h = Math.floor(total / 3600);
  const m = Math.floor((total % 3600) / 60);
  const sec = total % 60;
  return h > 0 ? `${h} h ${m} min` : m > 0 ? `${m} min ${sec} s` : `${sec} s`;
}

/** mm:ss or h:mm:ss for a running clock. */
export function formatClock(ms: number): string {
  const total = Math.max(0, Math.floor(ms / 1000));
  const h = Math.floor(total / 3600);
  const mm = String(Math.floor((total % 3600) / 60)).padStart(2, '0');
  const ss = String(total % 60).padStart(2, '0');
  return h > 0 ? `${h}:${mm}:${ss}` : `${mm}:${ss}`;
}

export function formatDateTime(iso: string | null): string {
  if (!iso) return '—';
  return new Date(iso).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' });
}

export function formatBytes(n: number): string {
  if (n < 1024) return `${n} B`;
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(0)} KB`;
  if (n < 1024 ** 3) return `${(n / 1024 / 1024).toFixed(1)} MB`;
  return `${(n / 1024 ** 3).toFixed(2)} GB`;
}
