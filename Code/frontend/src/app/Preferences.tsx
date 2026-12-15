import { createContext, useContext, useEffect, useMemo, useState, type ReactNode } from 'react';
import { useMediaQuery } from './useAsync';

export type ThemePref = 'light' | 'system';
interface Prefs {
  reducedMotion: boolean;
  theme: ThemePref;
  setReducedMotion(v: boolean): void;
  setTheme(v: ThemePref): void;
}

const KEY = 'sf.prefs';
const PrefsContext = createContext<Prefs | null>(null);

function load(): { reducedMotion: boolean; theme: ThemePref } {
  try {
    const raw = JSON.parse(localStorage.getItem(KEY) ?? '{}') as Partial<{ reducedMotion: boolean; theme: ThemePref }>;
    return { reducedMotion: raw.reducedMotion === true, theme: raw.theme === 'system' ? 'system' : 'light' };
  } catch {
    return { reducedMotion: false, theme: 'light' };
  }
}

export function usePrefs(): Prefs {
  const ctx = useContext(PrefsContext);
  if (!ctx) throw new Error('usePrefs must be used inside <PreferencesProvider>');
  return ctx;
}

/** Display preferences (per device). Workspace stays light unless the user opts into following the OS. */
export function PreferencesProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState(load);
  const osDark = useMediaQuery('(prefers-color-scheme: dark)');

  useEffect(() => {
    try {
      localStorage.setItem(KEY, JSON.stringify(state));
    } catch {
      // storage unavailable (private mode): preferences last for this tab only
    }
    const root = document.documentElement;
    root.dataset.reducedMotion = String(state.reducedMotion);
    if (state.theme === 'system' && osDark) root.dataset.theme = 'dark';
    else delete root.dataset.theme;
  }, [state, osDark]);

  const value = useMemo<Prefs>(
    () => ({
      ...state,
      setReducedMotion: (v) => setState((p) => ({ ...p, reducedMotion: v })),
      setTheme: (v) => setState((p) => ({ ...p, theme: v })),
    }),
    [state],
  );
  return <PrefsContext.Provider value={value}>{children}</PrefsContext.Provider>;
}
