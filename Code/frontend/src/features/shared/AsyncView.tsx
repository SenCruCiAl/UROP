import type { ReactNode } from 'react';
import { ErrorState, Skeleton } from '../../design';
import type { AsyncState } from '../../app/useAsync';
import p from './page.module.css';

/** Loading -> skeleton, error -> ErrorState with retry, success -> children(data). Empty handling stays with the caller. */
export function AsyncView<T>({
  state,
  children,
  errorTitle,
  skeletonRows = 4,
}: {
  state: AsyncState<T> & { reload: () => void };
  children: (data: T) => ReactNode;
  errorTitle?: string;
  skeletonRows?: number;
}) {
  if (state.status === 'loading') return <Skeleton count={skeletonRows} height={20} />;
  if (state.status === 'error') return <ErrorState title={errorTitle} error={state.error} onRetry={state.reload} />;
  return <>{children(state.data)}</>;
}

export function PageHeader({ title, subtitle, actions }: { title: string; subtitle?: ReactNode; actions?: ReactNode }) {
  return (
    <div className={p.header}>
      <div>
        <h1 className={p.title}>{title}</h1>
        {subtitle && <p className={p.subtitle}>{subtitle}</p>}
      </div>
      {actions && <div className={p.row}>{actions}</div>}
    </div>
  );
}
