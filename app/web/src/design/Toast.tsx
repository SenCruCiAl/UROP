import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from 'react';
import { X } from 'lucide-react';
import { IconButton } from './Button';
import { TONE_ICON, type Tone } from './StatusBadge';
import s from './design.module.css';

interface Toast {
  id: number;
  tone: Exclude<Tone, 'neutral'>;
  message: string;
}

interface ToastApi {
  push(t: Omit<Toast, 'id'>): void;
  /** While true (an active simulation session), toasts are held and shown afterwards. */
  setSuppressed(v: boolean): void;
}

const ToastContext = createContext<ToastApi | null>(null);

export function useToast(): ToastApi {
  const ctx = useContext(ToastContext);
  if (!ctx) throw new Error('useToast must be used inside <ToastProvider>');
  return ctx;
}

export function ToastProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<Toast[]>([]);
  const [suppressed, setSuppressed] = useState(false);
  const seq = useRef(0);

  const dismiss = useCallback((id: number) => setToasts((all) => all.filter((t) => t.id !== id)), []);
  const push = useCallback((t: Omit<Toast, 'id'>) => setToasts((all) => [...all, { ...t, id: ++seq.current }]), []);

  // auto-dismiss non-critical toasts, only while visible
  useEffect(() => {
    if (suppressed) return;
    const timers = toasts.filter((t) => t.tone !== 'critical').map((t) => setTimeout(() => dismiss(t.id), 6000));
    return () => timers.forEach(clearTimeout);
  }, [toasts, suppressed, dismiss]);

  const value = useMemo(() => ({ push, setSuppressed }), [push]);

  return (
    <ToastContext.Provider value={value}>
      {children}
      <div className={s.toastRegion} role="status" aria-live="polite" aria-relevant="additions">
        {!suppressed &&
          toasts.map((t) => {
            const Icon = TONE_ICON[t.tone];
            return (
              <div key={t.id} className={`${s.toast} ${s[`tone-${t.tone}`]}`}>
                <Icon size={18} aria-hidden="true" />
                <span style={{ flex: 1, color: 'var(--sf-color-text)' }}>{t.message}</span>
                <IconButton label="Dismiss notification" icon={X} onClick={() => dismiss(t.id)} />
              </div>
            );
          })}
      </div>
    </ToastContext.Provider>
  );
}
