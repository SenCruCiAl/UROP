import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { MapPinOff } from 'lucide-react';
import { AuthProvider, RequireAuth } from './AuthContext';
import { PreferencesProvider } from './Preferences';
import { MANAGE_NAV, Shell, WORKSPACE_NAV } from './Shell';
import { ButtonLink, EmptyState, ToastProvider } from '../design';
import { LoginPage } from '../features/auth/LoginPage';
import { DashboardPage } from '../features/dashboard/DashboardPage';
import { LibraryPage } from '../features/catalogue/LibraryPage';
import { SimulationDetailsPage } from '../features/catalogue/SimulationDetailsPage';
import { SessionPrepPage } from '../features/session/SessionPrepPage';
import { ActiveSessionPage } from '../features/session/ActiveSessionPage';
import { SessionHistoryPage } from '../features/history/SessionHistoryPage';
import { SessionReviewPage } from '../features/history/SessionReviewPage';
import { ReportsPage } from '../features/reports/ReportsPage';
import { SettingsPage } from '../features/settings/SettingsPage';
import { ArAccessPage } from '../features/ar/ArAccessPage';
import {
  ManageAuditPage,
  ManageAvailabilityPage,
  ManageContentPage,
  ManageOrganisationPage,
  ManageOverviewPage,
  ManagePermissionsPage,
  ManageUsersPage,
} from '../features/manage/ManagePages';

function NotFound() {
  return <EmptyState icon={MapPinOff} title="Page not found" action={<ButtonLink to="/">Go to dashboard</ButtonLink>} />;
}

// Role guards are UI convenience only: the backend enforces every permission.
export function App() {
  return (
    <PreferencesProvider>
      <ToastProvider>
        <AuthProvider>
          <BrowserRouter>
            <Routes>
              <Route path="/login" element={<LoginPage />} />
              {/* The desktop shell loads app://surgiflow/index.html; treat it as the root. */}
              <Route path="/index.html" element={<Navigate to="/" replace />} />

              <Route
                path="/session/:id/active"
                element={
                  <RequireAuth>
                    <ActiveSessionPage />
                  </RequireAuth>
                }
              />

              <Route
                element={
                  <RequireAuth>
                    <Shell nav={WORKSPACE_NAV} />
                  </RequireAuth>
                }
              >
                <Route index element={<DashboardPage />} />
                <Route path="library" element={<LibraryPage />} />
                <Route path="library/:id" element={<SimulationDetailsPage />} />
                <Route path="library/:id/prepare" element={<SessionPrepPage />} />
                <Route path="sessions" element={<SessionHistoryPage />} />
                <Route path="sessions/:id" element={<SessionReviewPage />} />
                <Route path="reports" element={<ReportsPage />} />
                <Route path="settings" element={<SettingsPage />} />
                <Route path="ar" element={<ArAccessPage />} />
                <Route path="*" element={<NotFound />} />
              </Route>

              <Route
                path="/manage"
                element={
                  <RequireAuth roles={['org_admin', 'content_manager']}>
                    <Shell nav={MANAGE_NAV} area="Management" />
                  </RequireAuth>
                }
              >
                <Route index element={<ManageOverviewPage />} />
                <Route path="availability" element={<ManageAvailabilityPage />} />
                <Route path="content" element={<ManageContentPage />} />
                <Route path="users" element={<RequireAuth roles={['org_admin']}><ManageUsersPage /></RequireAuth>} />
                <Route path="organisation" element={<RequireAuth roles={['org_admin']}><ManageOrganisationPage /></RequireAuth>} />
                <Route path="permissions" element={<RequireAuth roles={['org_admin']}><ManagePermissionsPage /></RequireAuth>} />
                <Route path="audit" element={<RequireAuth roles={['org_admin']}><ManageAuditPage /></RequireAuth>} />
                <Route path="*" element={<NotFound />} />
              </Route>
            </Routes>
          </BrowserRouter>
        </AuthProvider>
      </ToastProvider>
    </PreferencesProvider>
  );
}
