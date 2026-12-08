import { describe, expect, it } from 'vitest';
import { clearHistory, getHistory, saveEntry } from '../history';

describe('session history', () => {
  it('prepends newest entries and enforces the 50-entry cap', () => {
    for (let i = 1; i <= 55; i++) {
      saveEntry({ feature: 'jam', question: `Topic ${i}`, userAnswer: `Answer ${i}` });
    }
    const entries = getHistory();
    expect(entries).toHaveLength(50);
    expect(entries[0].question).toBe('Topic 55');
    expect(entries[49].question).toBe('Topic 6');
  });

  it('recovers gracefully from corrupt storage and clears cleanly', () => {
    localStorage.setItem('talkcouch_history', 'corrupt-json');
    expect(getHistory()).toEqual([]);

    saveEntry({ feature: 'interview', question: 'STAR question' });
    expect(getHistory()).toHaveLength(1);
    clearHistory();
    expect(getHistory()).toEqual([]);
  });
});
