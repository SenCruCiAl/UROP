import { describe, expect, it, vi } from 'vitest';
import { fireEvent, render, screen } from '@testing-library/react';
import { ConfirmDialog } from './Dialog';

function setup() {
  const onConfirm = vi.fn();
  const onCancel = vi.fn();
  render(<ConfirmDialog open title="End this session?" message="Recorded as aborted." confirmLabel="End session" tone="danger" onConfirm={onConfirm} onCancel={onCancel} />);
  return { onConfirm, onCancel };
}

describe('ConfirmDialog', () => {
  it('is a labelled modal alertdialog with focus on the safe (cancel) action', () => {
    setup();
    const dialog = screen.getByRole('alertdialog', { name: 'End this session?' });
    expect(dialog.getAttribute('aria-modal')).toBe('true');
    expect(document.activeElement).toBe(screen.getByRole('button', { name: 'Cancel' }));
  });

  it('does not confirm on Escape or Cancel', () => {
    const { onConfirm, onCancel } = setup();
    fireEvent.keyDown(document, { key: 'Escape' });
    fireEvent.click(screen.getByRole('button', { name: 'Cancel' }));
    expect(onCancel).toHaveBeenCalledTimes(2);
    expect(onConfirm).not.toHaveBeenCalled();
  });

  it('confirms only through the explicit confirm button', () => {
    const { onConfirm } = setup();
    fireEvent.click(screen.getByRole('button', { name: 'End session' }));
    expect(onConfirm).toHaveBeenCalledTimes(1);
  });
});
