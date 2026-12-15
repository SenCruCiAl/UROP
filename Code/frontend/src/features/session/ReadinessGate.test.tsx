import { describe, expect, it, vi } from 'vitest';
import { fireEvent, render, screen } from '@testing-library/react';
import { ReadinessGate } from './ReadinessGate';
import type { ReadinessCheck } from '../../services/bridge';

const pass: ReadinessCheck = { id: 'runtime', label: 'Simulation runtime', status: 'pass', detail: 'Installed.' };
const warn: ReadinessCheck = { id: 'hardware', label: 'Hardware', status: 'warn', detail: 'GPU not identified.' };
const fail: ReadinessCheck = { id: 'assets', label: 'Simulation assets', status: 'fail', detail: 'Package not installed.' };

const startButton = () => screen.getByRole('button', { name: /start session/i }) as HTMLButtonElement;

describe('ReadinessGate', () => {
  it('disables Start and lists the reason when any check fails', () => {
    const onStart = vi.fn();
    render(<ReadinessGate checks={[pass, warn, fail]} onStart={onStart} />);
    expect(startButton().disabled).toBe(true);
    expect(screen.getByText('Simulation assets: Package not installed.')).toBeTruthy();
    fireEvent.click(startButton());
    expect(onStart).not.toHaveBeenCalled();
  });

  it('disables Start when no checks were reported', () => {
    render(<ReadinessGate checks={[]} onStart={vi.fn()} />);
    expect(startButton().disabled).toBe(true);
  });

  it('disables Start for an external blocking reason even if checks pass', () => {
    render(<ReadinessGate checks={[pass]} onStart={vi.fn()} blockedReasons={['Simulation availability is “restricted”.']} />);
    expect(startButton().disabled).toBe(true);
  });

  it('enables Start when checks pass or only warn', () => {
    const onStart = vi.fn();
    render(<ReadinessGate checks={[pass, warn]} onStart={onStart} />);
    expect(startButton().disabled).toBe(false);
    fireEvent.click(startButton());
    expect(onStart).toHaveBeenCalledTimes(1);
  });
});
