import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react';
import { Navigate, useLocation } from 'react-router-dom';
import { ShieldAlert } from 'lucide-react';
import { api } from '../services/api';
import { getBridge } from '../services/bridge';
import type { Me, Role } from '../services/types';
import { ButtonLink, EmptyState, Skeleton } from '../design';

interface AuthValue {
  user: Me | null;
  ready: boolean;
  login(email: string, password: string): Promise<void>;
  logout(): Promise<void>;
  hasRole(...roles: Role[]): boolean;
}

const AuthContext = createContext<AuthValue | null>(null);

export function useAuth(): AuthValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside <AuthProvider>');
  return ctx;
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<Me | null>(null);
  const [ready, setReady] = useState(false);

  useEffect(() => {
    api
      .me()
      .then(setUser, () => setUser(null))
      .finally(() => setReady(true));
  }, []);

  // Desktop services got a 401: me() makes the API client refresh, which hands the new token
  // to the shell (syncDesktopSession). If refresh fails the user is signed out.
  useEffect(
    () =>
      getBridge().bridge.auth.onAuthRequired(() => {
        api.me().then(setUser, () => setUser(null));
      }),
    [],
  );

  useEffect(() => {
    if (ready && !user) getBridge().bridge.auth.clear().catch(() => undefined);
  }, [ready, user]);

  const login = useCallback(async (email: string, password: string) => {
    setUser(await api.login(email, password));
  }, []);

  const logout = useCallback(async () => {
    try {
      await api.logout();
    } finally {
      setUser(null);
      await getBridge().bridge.auth.clear().catch(() => undefined);
    }
  }, []);

  const hasRole = useCallback((...roles: Role[]) => !!user && user.roles.some((r) => roles.includes(r)), [user]);

  const value = useMemo(() => ({ user, ready, login, logout, hasRole }), [user, ready, login, logout, hasRole]);
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

/**
 * Route guard. NOTE: the backend enforces every permission (contracts section 3);
 * hiding or guarding routes in the UI is a convenience only, never a security boundary.
 */
export function RequireAuth({ roles, children }: { roles?: Role[]; children: ReactNode }) {
  const { user, ready, hasRole } = useAuth();
  const location = useLocation();
  if (!ready)
    return (
      <div style={{ padding: 32 }}>
        <Skeleton count={4} height={20} />
      </div>
    );
  if (!user) return <Navigate to="/login" replace state={{ from: location.pathname + location.search }} />;
  if (roles && !hasRole(...roles))
    return (
      // div, not main: this view can render inside the Shell's <main>
      <div style={{ padding: 32 }}>
        <EmptyState icon={ShieldAlert} title="You do not have access to this area" action={<ButtonLink to="/">Back to dashboard</ButtonLink>}>
          <p>This area needs one of these roles: {roles.join(', ')}. Ask your organisation administrator if you need access.</p>
        </EmptyState>
      </div>
    );
  return <>{children}</>;
}
