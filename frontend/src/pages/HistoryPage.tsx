import { useState, useMemo } from 'react';
import Markdown from 'react-markdown';
import {
  getHistory,
  clearHistory,
  FEATURE_LABELS,
  type HistoryEntry,
  type PracticeFeature,
} from '../lib/history';
import { Button } from '@/components/ui/button';
import { SpeechMetricsBar } from '@/components/speech-metrics';

function EntryCard({ entry }: { entry: HistoryEntry }) {
  const [expanded, setExpanded] = useState(false);
  const date = new Date(entry.timestamp).toLocaleString();

  return (
    <div className="border rounded-md p-4 min-w-0 overflow-hidden">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-3 min-w-0">
          <span className="text-xs font-semibold px-2 py-1 bg-gray-200 rounded-full">
            {FEATURE_LABELS[entry.feature]}
          </span>
          <span className="text-sm text-gray-500">{date}</span>
          {entry.accuracy && (
            <span className="text-sm font-semibold text-blue-600">{entry.accuracy}</span>
          )}
          {entry.score !== undefined && entry.totalScore !== undefined && (
            <span className="text-sm font-semibold text-blue-600">
              {entry.score}/{entry.totalScore} chars
            </span>
          )}
          {entry.metrics?.wpm !== undefined && entry.metrics.wpm !== null && (
            <span className="text-xs font-medium px-2 py-0.5 bg-slate-100 text-slate-700 rounded-full">
              {entry.metrics.wpm} WPM
            </span>
          )}
          {entry.metrics && entry.metrics.word_count > 0 && (
            <span className="text-xs font-medium px-2 py-0.5 bg-amber-50 text-amber-800 rounded-full">
              {entry.metrics.filler_count} fillers
            </span>
          )}
        </div>
        <button
          onClick={() => setExpanded(e => !e)}
          className="text-sm text-gray-500 hover:text-gray-800 shrink-0"
        >
          {expanded ? 'Hide ▲' : 'Show ▼'}
        </button>
      </div>

      <p className="mt-2 text-sm font-medium truncate" title={entry.question}>
        {entry.question}
      </p>

      {expanded && (
        <div className="mt-3 space-y-2 text-sm break-words">
          {entry.userAnswer && (
            <div>
              <span className="font-semibold">Your response: </span>
              <span className="italic text-gray-700">"{entry.userAnswer}"</span>
            </div>
          )}
          {entry.metrics && <SpeechMetricsBar metrics={entry.metrics} />}
          {entry.feedback && (
            <div>
              <span className="font-semibold">Feedback: </span>
              <div className="prose prose-sm max-w-none mt-1 text-gray-700">
                <Markdown>{entry.feedback}</Markdown>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

export default function HistoryPage() {
  const [history, setHistory] = useState<HistoryEntry[]>(getHistory);
  const [filter, setFilter] = useState<'all' | PracticeFeature>('all');

  const handleClear = () => {
    clearHistory();
    setHistory([]);
  };

  const stats = useMemo(() => {
    const withMetrics = history.filter(e => e.metrics && e.metrics.word_count > 0);
    const withWpm = withMetrics.filter(e => e.metrics?.wpm !== null && e.metrics?.wpm !== undefined);
    const avgWpm = withWpm.length
      ? Math.round(withWpm.reduce((sum, e) => sum + (e.metrics?.wpm ?? 0), 0) / withWpm.length)
      : null;
    const avgFillerRate = withMetrics.length
      ? (
          withMetrics.reduce((sum, e) => sum + (e.metrics?.filler_rate_pct ?? 0), 0) /
          withMetrics.length
        ).toFixed(1)
      : null;
    const totalWords = withMetrics.reduce((sum, e) => sum + (e.metrics?.word_count ?? 0), 0);
    const recentTrend = [...withMetrics].slice(0, 8).reverse();
    return { avgWpm, avgFillerRate, totalWords, recentTrend };
  }, [history]);

  const filtered = filter === 'all' ? history : history.filter(e => e.feature === filter);
  const presentFeatures = Array.from(new Set(history.map(e => e.feature)));

  if (history.length === 0) {
    return (
      <div>
        <h1 className="text-2xl font-bold">History &amp; Progress</h1>
        <p className="mt-4 text-gray-500">
          No sessions recorded yet. Complete a practice session to track your progress and speech analytics here.
        </p>
      </div>
    );
  }

  return (
    <div className="min-w-0">
      <div className="flex items-center justify-between mb-6">
        <h1 className="text-2xl font-bold">History &amp; Progress</h1>
        <Button variant="destructive" onClick={handleClear}>Clear All</Button>
      </div>

      {/* Progress Summary Cards */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 mb-6">
        <div className="p-3 bg-slate-50 border rounded-lg">
          <p className="text-xs text-gray-500">Sessions</p>
          <p className="text-xl font-bold text-gray-900">{history.length}</p>
        </div>
        <div className="p-3 bg-slate-50 border rounded-lg">
          <p className="text-xs text-gray-500">Avg Pace</p>
          <p className="text-xl font-bold text-gray-900">
            {stats.avgWpm !== null ? `${stats.avgWpm} WPM` : '—'}
          </p>
        </div>
        <div className="p-3 bg-slate-50 border rounded-lg">
          <p className="text-xs text-gray-500">Avg Filler Rate</p>
          <p className="text-xl font-bold text-gray-900">
            {stats.avgFillerRate !== null ? `${stats.avgFillerRate}%` : '—'}
          </p>
        </div>
        <div className="p-3 bg-slate-50 border rounded-lg">
          <p className="text-xs text-gray-500">Words Practiced</p>
          <p className="text-xl font-bold text-gray-900">{stats.totalWords}</p>
        </div>
      </div>

      {/* Recent Filler-Rate Trend Mini Chart */}
      {stats.recentTrend.length >= 2 && (
        <div className="mb-6 p-4 bg-slate-50 border rounded-lg">
          <p className="text-xs font-semibold text-gray-600 mb-3">
            Recent Sessions — Filler Rate % (lower is cleaner)
          </p>
          <div className="flex items-end gap-2 h-20">
            {stats.recentTrend.map((entry) => {
              const rate = entry.metrics?.filler_rate_pct ?? 0;
              const heightPct = Math.min(Math.max(rate * 8, 8), 100);
              const color =
                rate === 0 ? 'bg-green-500' : rate <= 4 ? 'bg-amber-400' : 'bg-red-400';
              return (
                <div key={entry.id} className="flex-1 flex flex-col items-center gap-1 min-w-0">
                  <span className="text-[10px] text-gray-500">{rate}%</span>
                  <div className="w-full flex items-end justify-center h-12">
                    <div
                      className={`w-full max-w-8 rounded-t ${color}`}
                      style={{ height: `${heightPct}%` }}
                      title={`${FEATURE_LABELS[entry.feature]}: ${rate}% fillers`}
                    />
                  </div>
                  <span className="text-[10px] text-gray-500 truncate w-full text-center">
                    {FEATURE_LABELS[entry.feature]}
                  </span>
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* Module Filters */}
      {presentFeatures.length > 1 && (
        <div className="flex flex-wrap gap-2 mb-4">
          <Button
            size="sm"
            variant={filter === 'all' ? 'default' : 'outline'}
            onClick={() => setFilter('all')}
          >
            All ({history.length})
          </Button>
          {presentFeatures.map((feat) => (
            <Button
              key={feat}
              size="sm"
              variant={filter === feat ? 'default' : 'outline'}
              onClick={() => setFilter(feat)}
            >
              {FEATURE_LABELS[feat]}
            </Button>
          ))}
        </div>
      )}

      <div className="space-y-3">
        {filtered.map(entry => (
          <EntryCard key={entry.id} entry={entry} />
        ))}
      </div>
    </div>
  );
}
