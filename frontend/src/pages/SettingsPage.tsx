import { useState, useEffect } from 'react';
import { Eye, EyeOff, ExternalLink, ShieldCheck, SlidersHorizontal } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import {
  getApiKey,
  getApiKeyStorageMode,
  setApiKey,
  clearApiKey,
  maskApiKey,
  type ApiKeyStorageMode,
} from '../lib/apiKey';
import {
  ACCENT_LABELS,
  DIFFICULTY_LABELS,
  getPreferences,
  setPreferences,
  type Accent,
  type Difficulty,
} from '../lib/preferences';

export default function SettingsPage() {
  const [keyInput, setKeyInput] = useState('');
  const [visible, setVisible] = useState(false);
  const [persist, setPersist] = useState(false);
  const [saved, setSaved] = useState(false);
  const [storageMode, setStorageMode] = useState<ApiKeyStorageMode>(null);
  const [maskedKey, setMaskedKey] = useState('');
  const [difficulty, setDifficulty] = useState<Difficulty>('intermediate');
  const [accent, setAccent] = useState<Accent>('us');
  const [prefsSaved, setPrefsSaved] = useState(false);

  const syncKeyState = () => {
    const existing = getApiKey();
    const mode = getApiKeyStorageMode();
    setStorageMode(mode);
    setMaskedKey(existing ? maskApiKey(existing) : '');
    setPersist(mode === 'local');
  };

  useEffect(() => {
    syncKeyState();
    const prefs = getPreferences();
    setDifficulty(prefs.difficulty);
    setAccent(prefs.accent);
  }, []);

  const handlePreferenceChange = (nextDifficulty: Difficulty, nextAccent: Accent) => {
    setDifficulty(nextDifficulty);
    setAccent(nextAccent);
    setPreferences({ difficulty: nextDifficulty, accent: nextAccent });
    setPrefsSaved(true);
    setTimeout(() => setPrefsSaved(false), 2000);
  };

  const hasKey = storageMode !== null;

  const handleSave = () => {
    if (!keyInput.trim()) return;
    setApiKey(keyInput, persist);
    setKeyInput('');
    setVisible(false);
    syncKeyState();
    setSaved(true);
    setTimeout(() => setSaved(false), 3000);
  };

  const handleClear = () => {
    clearApiKey();
    setKeyInput('');
    setSaved(false);
    syncKeyState();
  };

  return (
    <div className="max-w-xl">
      <h1 className="text-2xl font-bold">Settings</h1>
      <p className="text-gray-500 mt-1 mb-6">
        Bring your own Google Gemini API key to use TalkCouch with your personal quota.
      </p>

      <div className="p-4 bg-blue-50 border border-blue-200 rounded-lg mb-6 text-sm text-blue-900 space-y-2">
        <div className="flex items-center gap-2 font-semibold">
          <ShieldCheck className="w-4 h-4 shrink-0 text-blue-700" />
          <span>How your API key is handled</span>
        </div>
        <ul className="list-disc list-inside space-y-1 text-blue-800">
          <li>
            <strong>Browser-only storage:</strong> Saved in <code>sessionStorage</code> by default
            (automatically cleared when you close this tab), or in <code>localStorage</code> only
            if you opt in below.
          </li>
          <li>
            <strong>Zero server persistence:</strong> Sent over HTTPS via the <code>X-Api-Key</code>{' '}
            header to call Google Gemini on your behalf, and never cached, logged, or stored on the
            server.
          </li>
          <li>
            <strong>Best practice:</strong> Create a dedicated key in Google AI Studio so you can
            monitor or revoke it anytime.
          </li>
        </ul>
        <a
          href="https://aistudio.google.com/app/apikey"
          target="_blank"
          rel="noopener noreferrer"
          className="inline-flex items-center gap-1 pt-1 font-semibold text-blue-700 hover:underline"
        >
          Get a free API key at Google AI Studio
          <ExternalLink className="w-3 h-3" />
        </a>
      </div>

      <div className="space-y-4">
        <div>
          <label className="text-sm font-medium text-gray-700 block mb-1">
            Current status
          </label>
          {hasKey ? (
            <div className="flex flex-wrap items-center gap-2">
              <span className="inline-flex items-center gap-1.5 text-sm font-medium text-green-700 bg-green-50 border border-green-200 px-3 py-1 rounded-full">
                <span className="w-2 h-2 rounded-full bg-green-500" />
                {storageMode === 'session'
                  ? 'Active for this tab session'
                  : 'Saved in this browser'}
              </span>
              <code className="text-xs text-gray-600 bg-gray-100 px-2 py-1 rounded">
                {maskedKey}
              </code>
            </div>
          ) : (
            <span className="inline-flex items-center gap-1.5 text-sm font-medium text-amber-800 bg-amber-50 border border-amber-200 px-3 py-1 rounded-full">
              <span className="w-2 h-2 rounded-full bg-amber-500" />
              No API key configured
            </span>
          )}
        </div>

        <div>
          <label className="text-sm font-medium text-gray-700 block mb-1">
            {hasKey ? 'Replace API key' : 'Enter Gemini API key'}
          </label>
          <div className="flex gap-2">
            <div className="relative flex-1">
              <Input
                type={visible ? 'text' : 'password'}
                placeholder="AIza..."
                autoComplete="off"
                spellCheck={false}
                value={keyInput}
                onChange={(e) => setKeyInput(e.target.value)}
                onKeyDown={(e) => e.key === 'Enter' && handleSave()}
                className="pr-10"
              />
              <button
                type="button"
                aria-label={visible ? 'Hide API key' : 'Show API key'}
                onClick={() => setVisible(v => !v)}
                className="absolute right-3 top-1/2 -translate-y-1/2 text-gray-400 hover:text-gray-600"
              >
                {visible ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
              </button>
            </div>
            <Button onClick={handleSave} disabled={!keyInput.trim()}>
              Save
            </Button>
          </div>
        </div>

        <label className="flex items-start gap-2 text-sm text-gray-600 cursor-pointer select-none">
          <input
            type="checkbox"
            checked={persist}
            onChange={(e) => setPersist(e.target.checked)}
            className="mt-1 rounded border-gray-300"
          />
          <span>
            Remember key across browser restarts (uses <code>localStorage</code>; leave unchecked on
            shared devices)
          </span>
        </label>

        {saved && (
          <p className="text-sm text-green-600 font-medium">API key saved successfully.</p>
        )}

        {hasKey && (
          <Button
            variant="outline"
            onClick={handleClear}
            className="text-red-600 border-red-200 hover:bg-red-50"
          >
            Remove saved key
          </Button>
        )}
      </div>

      <hr className="my-8" />

      <div className="space-y-4">
        <div className="flex items-center gap-2">
          <SlidersHorizontal className="w-5 h-5 text-gray-700" />
          <h2 className="text-lg font-semibold">Practice Preferences</h2>
        </div>
        <p className="text-sm text-gray-500">
          Customize question difficulty and spoken audio accent across all practice modules.
        </p>

        <div>
          <label className="text-sm font-medium text-gray-700 block mb-2">
            Difficulty Level
          </label>
          <div className="flex flex-wrap gap-2">
            {(Object.keys(DIFFICULTY_LABELS) as Difficulty[]).map((level) => (
              <Button
                key={level}
                type="button"
                variant={difficulty === level ? 'default' : 'outline'}
                size="sm"
                onClick={() => handlePreferenceChange(level, accent)}
              >
                {DIFFICULTY_LABELS[level]}
              </Button>
            ))}
          </div>
        </div>

        <div>
          <label className="text-sm font-medium text-gray-700 block mb-2">
            TTS Accent (Speech &amp; Summary)
          </label>
          <div className="flex flex-wrap gap-2">
            {(Object.keys(ACCENT_LABELS) as Accent[]).map((code) => (
              <Button
                key={code}
                type="button"
                variant={accent === code ? 'default' : 'outline'}
                size="sm"
                onClick={() => handlePreferenceChange(difficulty, code)}
              >
                {ACCENT_LABELS[code]}
              </Button>
            ))}
          </div>
        </div>

        {prefsSaved && (
          <p className="text-sm text-green-600 font-medium">Preferences updated.</p>
        )}
      </div>
    </div>
  );
}
