import { useEffect, useState, type FormEvent } from 'react';
import { Navigate, useLocation, useNavigate } from 'react-router-dom';
import { LogIn } from 'lucide-react';
import { useAuth } from '../../app/AuthContext';
import { Banner, Button, Card, TextField } from '../../design';
import { toError } from '../../services/errors';
import { IS_MOCK } from '../../services/api';
import { USERS } from '../../services/mockData';
import p from '../shared/page.module.css';

export function LoginPage() {
  const { user, login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const from = (location.state as { from?: string } | null)?.from ?? '/';
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [errors, setErrors] = useState<{ email?: string; password?: string }>({});
  const [failure, setFailure] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [slow, setSlow] = useState(false);

  useEffect(() => {
    if (!busy) return;
    const t = setTimeout(() => setSlow(true), 4000);
    return () => {
      clearTimeout(t);
      setSlow(false);
    };
  }, [busy]);

  if (user) return <Navigate to={from} replace />;

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    const next: { email?: string; password?: string } = {};
    if (!/^\S+@\S+\.\S+$/.test(email.trim())) next.email = 'Enter your work email address.';
    if (!password) next.password = 'Enter your password.';
    setErrors(next);
    setFailure(null);
    if (next.email || next.password) return;
    setBusy(true);
    try {
      await login(email, password);
      navigate(from, { replace: true });
    } catch (err) {
      setFailure(toError(err).message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <main id="main" className={p.center}>
      <div style={{ width: 'min(400px, 100%)', display: 'flex', flexDirection: 'column', gap: 16 }}>
        <div>
          <h1 className={p.title}>SurgiFlow</h1>
          <p className={p.subtitle}>Surgical training and simulation workstation</p>
        </div>
        <Card as="div">
          <form onSubmit={(e) => void submit(e)} noValidate className={p.stack} aria-label="Sign in">
            {failure && (
              <Banner tone="critical" title="Sign-in failed">
                {failure}
              </Banner>
            )}
            {slow && (
              <Banner tone="info" title="Waking up the server">
                The first sign-in after a quiet period can take about a minute. Please keep this window open.
              </Banner>
            )}
            <TextField
              label="Email"
              type="email"
              autoComplete="username"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              error={errors.email}
              required
            />
            <TextField
              label="Password"
              type="password"
              autoComplete="current-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              error={errors.password}
              required
            />
            <Button type="submit" variant="primary" icon={LogIn} disabled={busy} aria-busy={busy}>
              {busy ? 'Signing in…' : 'Sign in'}
            </Button>
          </form>
        </Card>
        {IS_MOCK && (
          <Banner tone="info" title="Demo mode (mock data)">
            <p>Use one of these fictional accounts with any password:</p>
            <ul className={p.list}>
              {USERS.map((u) => (
                <li key={u.id}>
                  <code>{u.email}</code> ({u.roles.join(', ')}
                  {u.status === 'suspended' ? ', suspended' : ''})
                </li>
              ))}
            </ul>
          </Banner>
        )}
      </div>
    </main>
  );
}
