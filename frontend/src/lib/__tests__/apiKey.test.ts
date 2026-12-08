import { describe, expect, it } from 'vitest';
import { clearApiKey, getApiKey, getApiKeyStorageMode, maskApiKey, setApiKey } from '../apiKey';

describe('apiKey storage', () => {
  it('stores keys in sessionStorage by default', () => {
    setApiKey('  AIzaTestKey123456  ');
    expect(getApiKey()).toBe('AIzaTestKey123456');
    expect(getApiKeyStorageMode()).toBe('session');
    expect(sessionStorage.getItem('talkcouch_api_key')).toBe('AIzaTestKey123456');
    expect(localStorage.getItem('talkcouch_api_key')).toBeNull();
  });

  it('persists to localStorage only when explicitly opted in and clears session copy', () => {
    setApiKey('AIzaSessionKey0001', false);
    expect(getApiKeyStorageMode()).toBe('session');

    setApiKey('AIzaLocalKey9999', true);
    expect(getApiKey()).toBe('AIzaLocalKey9999');
    expect(getApiKeyStorageMode()).toBe('local');
    expect(sessionStorage.getItem('talkcouch_api_key')).toBeNull();
  });

  it('clears both storages and masks keys safely', () => {
    setApiKey('AIzaSecretKey9876', true);
    expect(maskApiKey(getApiKey())).toBe('AIza••••9876');
    expect(maskApiKey('short')).toBe('••••••••');

    clearApiKey();
    expect(getApiKey()).toBe('');
    expect(getApiKeyStorageMode()).toBeNull();
  });
});
