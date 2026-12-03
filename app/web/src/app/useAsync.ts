import { useEffect, useState, type DependencyList } from 'react';
import { toError } from '../services/errors';

export type AsyncState<T> = { status: 'loading' } | { status: 'error'; error: Error } | { status: 'success'; data: T };

/** Runs fn when deps change; ignores results from superseded runs. reload() re-runs it. */
export function useAsync<T>(fn: () => Promise<T>, deps: DependencyList): AsyncState<T> & { reload: () => void } {
  const [state, setState] = useState<AsyncState<T>>({ status: 'loading' });
  const [nonce, setNonce] = useState(0);

  useEffect(() => {
    let live = true;
    setState({ status: 'loading' });
    fn().then(
      (data) => {
        if (live) setState({ status: 'success', data });
      },
      (e: unknown) => {
        if (live) setState({ status: 'error', error: toError(e) });
      },
    );
    return () => {
      live = false;
    };
    // fn is recreated every render; deps are the caller's declared inputs
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, nonce]);

  return { ...state, reload: () => setNonce((n) => n + 1) };
}

export function useMediaQuery(query: string): boolean {
  const get = () => typeof window !== 'undefined' && typeof window.matchMedia === 'function' && window.matchMedia(query).matches;
  const [matches, setMatches] = useState(get);
  useEffect(() => {
    if (typeof window.matchMedia !== 'function') return;
    const mql = window.matchMedia(query);
    const on = () => setMatches(mql.matches);
    on();
    mql.addEventListener('change', on);
    return () => mql.removeEventListener('change', on);
  }, [query]);
  return matches;
}

export const MOBILE_QUERY = '(max-width: 767px)';
