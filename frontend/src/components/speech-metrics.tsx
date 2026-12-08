import type { SpeechMetrics } from '../services/api';

const PACE_BADGES: Record<string, { label: string; className: string }> = {
  too_slow: { label: 'Slow pace', className: 'bg-amber-100 text-amber-800' },
  steady: { label: 'Steady pace', className: 'bg-green-100 text-green-800' },
  fast: { label: 'Fast pace', className: 'bg-blue-100 text-blue-800' },
  too_fast: { label: 'Very fast', className: 'bg-red-100 text-red-800' },
};

export function SpeechMetricsBar({ metrics }: { metrics: SpeechMetrics | null | undefined }) {
  if (!metrics || metrics.word_count === 0) return null;

  const fillerEntries = Object.entries(metrics.fillers);
  const fillerTone =
    metrics.filler_count === 0
      ? 'bg-green-50 border-green-200 text-green-800'
      : metrics.filler_rate_pct <= 4
        ? 'bg-amber-50 border-amber-200 text-amber-800'
        : 'bg-red-50 border-red-200 text-red-800';

  const pace = metrics.pace_label ? PACE_BADGES[metrics.pace_label] : null;

  return (
    <div className="mt-4 p-3 bg-white border rounded-md space-y-2">
      <div className="flex flex-wrap items-center gap-2 text-xs">
        <span className="font-semibold text-gray-700 mr-1">Speech Analytics:</span>

        <span className="px-2.5 py-1 rounded-full bg-slate-100 text-slate-700 font-medium">
          {metrics.word_count} words
        </span>

        {metrics.wpm !== null && (
          <span className="px-2.5 py-1 rounded-full bg-slate-100 text-slate-700 font-medium">
            {metrics.wpm} WPM
          </span>
        )}

        {pace && (
          <span className={`px-2.5 py-1 rounded-full font-medium ${pace.className}`}>
            {pace.label}
          </span>
        )}

        <span className={`px-2.5 py-1 rounded-full border font-medium ${fillerTone}`}>
          {metrics.filler_count} {metrics.filler_count === 1 ? 'filler' : 'fillers'} ({metrics.filler_rate_pct}%)
        </span>

        <span className="px-2.5 py-1 rounded-full bg-slate-100 text-slate-700 font-medium">
          {Math.round(metrics.lexical_diversity * 100)}% vocab variety
        </span>
      </div>

      {fillerEntries.length > 0 && (
        <div className="flex flex-wrap items-center gap-1.5 text-xs text-gray-600">
          <span className="font-medium">Detected fillers:</span>
          {fillerEntries.map(([word, count]) => (
            <span key={word} className="px-2 py-0.5 rounded bg-amber-50 border border-amber-200 text-amber-900">
              "{word}" ×{count}
            </span>
          ))}
        </div>
      )}
    </div>
  );
}
