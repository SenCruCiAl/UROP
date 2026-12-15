import { afterEach, describe, expect, it } from 'vitest';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { App } from './App';

// The desktop shell loads app://surgiflow/index.html (Code/app-core/shell/main.mjs), so the router
// starts on /index.html. It must behave like /, before and after login.
describe('shell entry /index.html', () => {
  afterEach(() => {
    sessionStorage.clear();
    window.history.replaceState(null, '', '/');
  });

  it('lands on the dashboard after login, not on "Page not found"', async () => {
    window.history.replaceState(null, '', '/index.html');
    render(<App />);

    fireEvent.change(await screen.findByLabelText(/email/i), { target: { value: 'alex.morgan@example.org' } });
    fireEvent.change(screen.getByLabelText(/password/i), { target: { value: 'x' } });
    fireEvent.click(screen.getByRole('button', { name: /sign in/i }));

    await waitFor(() => expect(window.location.pathname).toBe('/'), { timeout: 3000 });
    expect(screen.queryByText('Page not found')).toBeNull();
  });

  it('sends an already signed-in user from /index.html to /', async () => {
    sessionStorage.setItem('sf.mockUserId', 'u-1');
    window.history.replaceState(null, '', '/index.html');
    render(<App />);
    await waitFor(() => expect(window.location.pathname).toBe('/'), { timeout: 3000 });
    expect(screen.queryByText('Page not found')).toBeNull();
  });
});
