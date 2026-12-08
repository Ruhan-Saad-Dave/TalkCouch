import { describe, expect, it } from 'vitest';
import { getPreferences, setPreferences } from '../preferences';

describe('practice preferences', () => {
  it('returns sensible defaults when storage is empty or corrupted', () => {
    expect(getPreferences()).toEqual({ difficulty: 'intermediate', accent: 'us' });

    localStorage.setItem('talkcouch_preferences', '{not-json');
    expect(getPreferences()).toEqual({ difficulty: 'intermediate', accent: 'us' });

    localStorage.setItem('talkcouch_preferences', JSON.stringify({ difficulty: 'invalid', accent: 'zz' }));
    expect(getPreferences()).toEqual({ difficulty: 'intermediate', accent: 'us' });
  });

  it('persists valid difficulty and accent selections', () => {
    setPreferences({ difficulty: 'advanced', accent: 'uk' });
    expect(getPreferences()).toEqual({ difficulty: 'advanced', accent: 'uk' });
  });
});
