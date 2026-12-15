import { describe, expect, it, vi } from 'vitest';
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import type { RuntimeEvent, SurgiFlowBridge } from '../../services/bridge';
import type { SessionDetail } from '../../services/types';

// APP-1: "Resume from checkpoint" must create a NEW session linked to the crashed one; the crashed session stays interrupted.
const api = vi.hoisted(() => ({
  getSession: vi.fn(),
  endSession: vi.fn(),
  createSession: vi.fn(),
}));
vi.mock('../../services/api', () => ({ api }));

const listeners = new Set<(e: RuntimeEvent) => void>();
const launch = vi.fn(() => Promise.resolve());
const fakeBridge = {
  session: {
    launch,
    pause: vi.fn(),
    resume: vi.fn(),
    terminate: vi.fn(() => Promise.resolve()),
    onEvent: (cb: (e: RuntimeEvent) => void) => {
      listeners.add(cb);
      return () => listeners.delete(cb);
    },
  },
} as unknown as SurgiFlowBridge;
(window as unknown as { surgiflow: SurgiFlowBridge }).surgiflow = fakeBridge;

const { ActiveSessionPage } = await import('./ActiveSessionPage');
const { ToastProvider } = await import('../../design');

const session = (id: string): SessionDetail => ({
  id, simulationId: 'endo.molar', simulationTitle: 'Molar access', version: '1.0.0', device: 'desktop',
  status: 'in_progress', startedAt: '2026-12-01T00:00:00Z', endedAt: null, durationMs: null, events: [], summary: null,
});

describe('ActiveSessionPage crash recovery', () => {
  it('resume creates a new linked session and launches it with the old checkpoint; the old one ends interrupted', async () => {
    api.getSession.mockImplementation((id: string) => Promise.resolve(session(id)));
    api.endSession.mockResolvedValue(session('old'));
    api.createSession.mockResolvedValue(session('new'));
    render(
      <ToastProvider>
        <MemoryRouter initialEntries={['/session/old/active']}>
          <Routes>
            <Route path="/session/:id/active" element={<ActiveSessionPage />} />
          </Routes>
        </MemoryRouter>
      </ToastProvider>,
    );
    await screen.findByRole('timer');
    await waitFor(() => expect(listeners.size).toBe(1)); // the page subscribes in an effect, after the timer is on screen
    act(() => listeners.forEach((cb) => cb({ type: 'crashed', hasCheckpoint: true })));
    fireEvent.click(await screen.findByRole('button', { name: /resume from checkpoint/i }));

    await waitFor(() => expect(launch).toHaveBeenCalled());
    expect(api.endSession).toHaveBeenCalledWith('old', { status: 'interrupted', summary: { reason: 'runtime_crash' } });
    expect(api.createSession).toHaveBeenCalledWith({ simulationId: 'endo.molar', version: '1.0.0', device: 'desktop', resumedFromSessionId: 'old' });
    expect(launch).toHaveBeenCalledWith({ sessionId: 'new', simulationId: 'endo.molar', version: '1.0.0', resumeFromSessionId: 'old' });
    await waitFor(() => expect(api.getSession).toHaveBeenLastCalledWith('new'));

    // the resumed run's 'ended' is recorded on the NEW session only
    await waitFor(() => expect(screen.queryByText(/stopped unexpectedly/i)).toBeNull());
    await screen.findByRole('timer');
    await waitFor(() => expect(listeners.size).toBe(1)); // the page subscribes in an effect, after the timer is on screen
    act(() => listeners.forEach((cb) => cb({ type: 'ended', status: 'completed', summary: {} })));
    await waitFor(() => expect(api.endSession).toHaveBeenCalledWith('new', { status: 'completed', summary: {} }));
    expect(api.endSession).not.toHaveBeenCalledWith('old', expect.objectContaining({ status: 'completed' }));
  });
});
