const PREFS_KEY = 'talkcouch_preferences';

export type Difficulty = 'beginner' | 'intermediate' | 'advanced';
export type Accent = 'us' | 'uk' | 'in' | 'au';

export type PracticePreferences = {
  difficulty: Difficulty;
  accent: Accent;
};

const DEFAULT_PREFERENCES: PracticePreferences = {
  difficulty: 'intermediate',
  accent: 'us',
};

export const DIFFICULTY_LABELS: Record<Difficulty, string> = {
  beginner: 'Beginner',
  intermediate: 'Intermediate',
  advanced: 'Advanced',
};

export const ACCENT_LABELS: Record<Accent, string> = {
  us: 'US English',
  uk: 'UK English',
  in: 'Indian English',
  au: 'Australian English',
};

export function getPreferences(): PracticePreferences {
  try {
    const raw = localStorage.getItem(PREFS_KEY);
    if (!raw) return DEFAULT_PREFERENCES;
    const parsed = JSON.parse(raw) as Partial<PracticePreferences>;
    return {
      difficulty:
        parsed.difficulty && parsed.difficulty in DIFFICULTY_LABELS
          ? parsed.difficulty
          : DEFAULT_PREFERENCES.difficulty,
      accent:
        parsed.accent && parsed.accent in ACCENT_LABELS
          ? parsed.accent
          : DEFAULT_PREFERENCES.accent,
    };
  } catch {
    return DEFAULT_PREFERENCES;
  }
}

export function setPreferences(prefs: PracticePreferences): void {
  localStorage.setItem(PREFS_KEY, JSON.stringify(prefs));
}
