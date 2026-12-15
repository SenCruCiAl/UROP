import { useEffect, useRef, useState } from 'react';
import { Link, NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom';
import {
  Activity,
  ArrowLeft,
  Building2,
  ChartColumn,
  Glasses,
  History,
  KeyRound,
  LayoutDashboard,
  Layers,
  Library,
  LogOut,
  PanelLeftClose,
  PanelLeftOpen,
  ScrollText,
  Settings,
  Shield,
  ToggleRight,
  Users,
  type LucideIcon,
} from 'lucide-react';
import { useAuth } from './AuthContext';
import { getBridge } from '../services/bridge';
import type { Role } from '../services/types';
import { Button, ButtonLink, IconButton, StatusBadge } from '../design';
import { ROLE_LABEL } from '../features/shared/labels';
import s from './Shell.module.css';

export interface NavItem {
  to: string;
  label: string;
  icon: LucideIcon;
  /** Shown in the mobile bottom navigation (reduced scope). */
  mobile?: boolean;
  /** Convenience only: the backend enforces permissions. */
  roles?: Role[];
}

export const WORKSPACE_NAV: NavItem[] = [
  { to: '/', label: 'Dashboard', icon: LayoutDashboard, mobile: true },
  { to: '/library', label: 'Simulations', icon: Library },
  { to: '/sessions', label: 'Sessions', icon: History, mobile: true },
  { to: '/reports', label: 'Reports', icon: ChartColumn, mobile: true },
  { to: '/ar', label: 'AR access', icon: Glasses, mobile: true },
  { to: '/settings', label: 'Settings', icon: Settings },
  { to: '/manage', label: 'Management', icon: Shield, roles: ['org_admin', 'content_manager'] },
];

export const MANAGE_NAV: NavItem[] = [
  { to: '/manage', label: 'Overview', icon: Activity, mobile: true },
  { to: '/manage/users', label: 'Users', icon: Users, roles: ['org_admin'], mobile: true },
  { to: '/manage/organisation', label: 'Organisation', icon: Building2, roles: ['org_admin'] },
  { to: '/manage/permissions', label: 'Access permissions', icon: KeyRound, roles: ['org_admin'] },
  { to: '/manage/availability', label: 'Simulation availability', icon: ToggleRight, mobile: true },
  { to: '/manage/content', label: 'Content versions', icon: Layers },
  { to: '/manage/audit', label: 'Audit log', icon: ScrollText, roles: ['org_admin'], mobile: true },
];

function BridgeBadge() {
  const { kind } = getBridge();
  if (kind === 'desktop') return <StatusBadge tone="success" label="Desktop app" />;
  if (kind === 'simulated') return <StatusBadge tone="info" label="Simulated desktop bridge (dev)" />;
  return <StatusBadge tone="warning" label="Browser preview" />;
}

export function Shell({ nav, area }: { nav: NavItem[]; area?: string }) {
  const { user, hasRole, logout } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [railExpanded, setRailExpanded] = useState(false);
  const mainRef = useRef<HTMLElement>(null);
  const lastPath = useRef(location.pathname);

  // move focus to main content on route change so screen-reader and keyboard users start at the new page
  useEffect(() => {
    if (lastPath.current === location.pathname) return;
    lastPath.current = location.pathname;
    mainRef.current?.focus();
  }, [location.pathname]);

  const items = nav.filter((n) => !n.roles || hasRole(...n.roles));
  const isRoot = (to: string) => to === '/' || to === '/manage';

  const signOut = async () => {
    await logout();
    navigate('/login', { replace: true });
  };

  return (
    <div className={s.shell} data-rail={railExpanded ? 'expanded' : 'collapsed'}>
      <a className="skip-link" href="#main">
        Skip to main content
      </a>
      <header className={s.topbar}>
        <IconButton
          className={s.railToggle}
          label={railExpanded ? 'Collapse navigation' : 'Expand navigation'}
          icon={railExpanded ? PanelLeftClose : PanelLeftOpen}
          aria-expanded={railExpanded}
          aria-controls="primary-nav"
          onClick={() => setRailExpanded((v) => !v)}
        />
        <Link to={area ? '/manage' : '/'} className={s.brand}>
          SurgiFlow {area && <span className={s.area}>{area}</span>}
        </Link>
        <span className={s.spacer} />
        <span className={s.hideMobile}>
          <BridgeBadge />
        </span>
        {area && (
          <ButtonLink to="/" variant="ghost" size="small" icon={ArrowLeft} className={s.hideMobile}>
            Workspace
          </ButtonLink>
        )}
        {user && (
          <div className={s.user}>
            <span className={s.userName}>{user.name}</span>
            <span className={s.userRole}>{user.roles.map((r) => ROLE_LABEL[r]).join(', ')}</span>
          </div>
        )}
        <Button variant="ghost" size="small" icon={LogOut} onClick={() => void signOut()}>
          Sign out
        </Button>
      </header>

      <nav id="primary-nav" className={s.sidebar} aria-label={area ? `${area} navigation` : 'Primary navigation'}>
        <ul className={s.navList}>
          {items.map((n) => (
            <li key={n.to}>
              <NavLink to={n.to} end={isRoot(n.to)} className={s.navLink} title={n.label}>
                <n.icon className={s.navIcon} size={20} aria-hidden="true" />
                <span className={s.navLabel}>{n.label}</span>
              </NavLink>
            </li>
          ))}
        </ul>
      </nav>

      <main id="main" ref={mainRef} tabIndex={-1} className={s.main}>
        <Outlet />
      </main>

      <nav className={s.bottomNav} aria-label="Mobile navigation">
        <ul>
          {items
            .filter((n) => n.mobile)
            .map((n) => (
              <li key={n.to}>
                <NavLink to={n.to} end={isRoot(n.to)} className={s.bottomLink}>
                  <n.icon size={22} aria-hidden="true" />
                  {n.label}
                </NavLink>
              </li>
            ))}
        </ul>
      </nav>
    </div>
  );
}
