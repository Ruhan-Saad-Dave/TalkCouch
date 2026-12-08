import { describe, expect, it } from 'vitest';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import SettingsPage from '../SettingsPage';
import { getApiKeyStorageMode } from '../../lib/apiKey';
import { getPreferences } from '../../lib/preferences';

describe('SettingsPage', () => {
  it('saves API key to sessionStorage by default, masks it, and supports removal', async () => {
    const user = userEvent.setup();
    render(<SettingsPage />);

    expect(screen.getByText('No API key configured')).toBeInTheDocument();

    const input = screen.getByPlaceholderText('AIza...');
    await user.type(input, 'AIzaDemoSecretKey9999');
    await user.click(screen.getByRole('button', { name: 'Save' }));

    expect(screen.getByText('Active for this tab session')).toBeInTheDocument();
    expect(screen.getByText('AIza••••9999')).toBeInTheDocument();
    expect(getApiKeyStorageMode()).toBe('session');

    await user.click(screen.getByRole('button', { name: 'Remove saved key' }));
    expect(screen.getByText('No API key configured')).toBeInTheDocument();
    expect(getApiKeyStorageMode()).toBeNull();
  });

  it('persists difficulty and accent practice preferences', async () => {
    const user = userEvent.setup();
    render(<SettingsPage />);

    await user.click(screen.getByRole('button', { name: 'Advanced' }));
    await user.click(screen.getByRole('button', { name: 'UK English' }));

    expect(getPreferences()).toEqual({ difficulty: 'advanced', accent: 'uk' });
  });
});
