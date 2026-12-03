import { Ban, CircleCheck, CirclePause, CirclePlay, CircleDashed, Lock, TriangleAlert, FilePen, Eye, UserCheck } from 'lucide-react';
import { StatusBadge } from '../../design';
import type { Availability, SessionStatus, Validation } from '../../services/types';
import { AVAILABILITY_LABEL, SESSION_STATUS_LABEL } from './labels';

/** completed / interrupted / aborted are visually distinct by icon AND label, not colour alone. */
export function SessionStatusBadge({ status }: { status: SessionStatus }) {
  const label = SESSION_STATUS_LABEL[status];
  switch (status) {
    case 'completed':
      return <StatusBadge tone="success" icon={CircleCheck} label={label} />;
    case 'interrupted':
      return <StatusBadge tone="warning" icon={TriangleAlert} label={label} />;
    case 'aborted':
      return <StatusBadge tone="critical" icon={Ban} label={label} />;
    case 'in_progress':
      return <StatusBadge tone="info" icon={CirclePlay} label={label} />;
    case 'created':
      return <StatusBadge tone="neutral" icon={CircleDashed} label={label} />;
  }
}

/** Validation status is shown verbatim (contracts section 2). Never "validated" unless clinician-reviewed with reviewer + date. */
export function ValidationBadge({ validation }: { validation: Validation }) {
  const v = validation.status;
  if (v === 'clinician-reviewed' && validation.reviewedBy && validation.date)
    return <StatusBadge tone="success" icon={UserCheck} label={`clinician-reviewed (${validation.reviewedBy}, ${validation.date})`} />;
  if (v === 'internal-review') return <StatusBadge tone="info" icon={Eye} label="internal-review" />;
  // draft, or clinician-reviewed missing reviewer/date: shown as-is without a "validated" treatment
  return <StatusBadge tone="warning" icon={FilePen} label={v} />;
}

export function AvailabilityBadge({ availability }: { availability: Availability }) {
  const label = AVAILABILITY_LABEL[availability];
  if (availability === 'available') return <StatusBadge tone="success" icon={CircleCheck} label={label} />;
  if (availability === 'restricted') return <StatusBadge tone="neutral" icon={Lock} label={label} />;
  return <StatusBadge tone="neutral" icon={CirclePause} label={label} />;
}
