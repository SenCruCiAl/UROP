// APP-2: the review showed no events from the real backend and had no link to the session it resumed.
import { describe, expect, it } from 'vitest';
import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { Review } from './SessionReviewPage';
import type { SessionDetail } from '../../services/types';

const base: SessionDetail = {
  id: 's2', simulationId: 'sim', simulationTitle: 'Sim', version: '1.0.0', device: 'desktop', status: 'completed',
  startedAt: '2026-11-19T00:00:00Z', endedAt: null, durationMs: null, summary: null, replaySupported: false,
  events: [{ seq: 0, t: 1000, name: 'step_started', data: { step: 'access' } }], eventCount: 3,
};

describe('Session review', () => {
  it('lists recorded events, the server total, and links the resumed session', () => {
    render(<MemoryRouter><Review session={{ ...base, resumedFromSessionId: 's1' }} /></MemoryRouter>);
    expect(screen.getByText('step_started')).toBeTruthy();
    expect(screen.getByText('Showing the first 1 of 3 recorded events.')).toBeTruthy();
    expect(screen.getByRole('link', { name: 's1' }).getAttribute('href')).toBe('/sessions/s1');
  });

  it('has no resume line for a fresh session', () => {
    render(<MemoryRouter><Review session={{ ...base, eventCount: 1 }} /></MemoryRouter>);
    expect(screen.queryByText(/Resumed from/)).toBeNull();
    expect(screen.queryByText(/Showing the first/)).toBeNull();
  });
});
