import { describe, expect, it } from 'vitest';
import { render, screen } from '@testing-library/react';
import { StatusBadge } from './StatusBadge';

describe('StatusBadge', () => {
  it('renders both a text label and an icon (never colour alone)', () => {
    render(<StatusBadge tone="critical" label="Aborted" />);
    expect(screen.getByText('Aborted')).toBeTruthy();
    const icon = screen.getByTestId('status-icon');
    expect(icon.tagName.toLowerCase()).toBe('svg');
    expect(icon.getAttribute('aria-hidden')).toBe('true');
  });
});
