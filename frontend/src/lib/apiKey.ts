const STORAGE_KEY = 'talkcouch_api_key';

export type ApiKeyStorageMode = 'session' | 'local' | null;

export const getApiKey = (): string =>
  sessionStorage.getItem(STORAGE_KEY) ?? localStorage.getItem(STORAGE_KEY) ?? '';

export const getApiKeyStorageMode = (): ApiKeyStorageMode => {
  if (sessionStorage.getItem(STORAGE_KEY)) return 'session';
  if (localStorage.getItem(STORAGE_KEY)) return 'local';
  return null;
};

export const setApiKey = (key: string, persist = false): void => {
  const trimmed = key.trim();
  clearApiKey();
  if (!trimmed) return;
  if (persist) {
    localStorage.setItem(STORAGE_KEY, trimmed);
  } else {
    sessionStorage.setItem(STORAGE_KEY, trimmed);
  }
};

export const clearApiKey = (): void => {
  sessionStorage.removeItem(STORAGE_KEY);
  localStorage.removeItem(STORAGE_KEY);
};

export const maskApiKey = (key: string): string => {
  if (key.length <= 8) return '••••••••';
  return `${key.slice(0, 4)}••••${key.slice(-4)}`;
};
