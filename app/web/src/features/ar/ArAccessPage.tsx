import { Glasses } from 'lucide-react';
import { ButtonLink, EmptyState } from '../../design';
import { PageHeader } from '../shared/AsyncView';
import p from '../shared/page.module.css';

/** Entry point for AR access. No AR simulations are published in this version. */
export function ArAccessPage() {
  return (
    <div className={p.page}>
      <PageHeader title="AR access" />
      <EmptyState icon={Glasses} title="No AR simulations are available yet" action={<ButtonLink to="/sessions">Review your sessions</ButtonLink>}>
        <p>AR sessions will need a supported device and the SurgiFlow desktop application. Nothing can be launched from this page in this version.</p>
      </EmptyState>
    </div>
  );
}
