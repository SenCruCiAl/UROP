import { describe, expect, it } from 'vitest';
import { render, screen, within } from '@testing-library/react';
import { ProcedureOverview, ProcedureStatusBadge } from './ProcedurePanel';
import { SIMULATIONS } from '../../services/mockData';

const procedure = {
  title: 'Fixture procedure',
  validationStatus: 'draft' as const,
  disclaimer: 'Fixture disclaimer.',
  steps: [{ id: 'a', title: 'First step', goal: 'First goal' }, { id: 'b', title: 'Second step', goal: 'Second goal' }],
  instruments: [{ id: 'probe', name: 'Fixture probe' }],
  metrics: [{ id: 'elapsed', name: 'Elapsed time', unit: 's' }],
  errors: [{ id: 'off', name: 'Off target' }],
};

describe('ProcedureOverview', () => {
  it('lists steps in order, instruments, metrics with units and errors', () => {
    render(<ProcedureOverview procedure={procedure} />);
    const steps = within(screen.getByRole('list', { name: /steps/i })).getAllByRole('listitem');
    expect(steps.map((li) => li.textContent)).toEqual(['First step: First goal', 'Second step: Second goal']);
    expect(screen.getByText('Fixture probe')).toBeTruthy();
    expect(screen.getByText('Elapsed time (s)')).toBeTruthy();
    expect(screen.getByText('Off target')).toBeTruthy();
    expect(screen.getByText('Fixture disclaimer.')).toBeTruthy();
  });

  it('shows draft as icon + text, never colour alone', () => {
    render(<ProcedureStatusBadge status="draft" />);
    expect(screen.getByText('Draft — not clinically reviewed')).toBeTruthy();
    expect(screen.getByTestId('status-icon').tagName.toLowerCase()).toBe('svg');
  });

  it('mock data carries the root canal entry with a procedure and AR (phone)', () => {
    const sim = SIMULATIONS.find((s) => s.id === 'endo.root-canal-access');
    expect(sim?.procedure?.steps.length).toBeGreaterThan(0);
    expect(sim?.hardware).toContain('AR (phone)');
  });
});
