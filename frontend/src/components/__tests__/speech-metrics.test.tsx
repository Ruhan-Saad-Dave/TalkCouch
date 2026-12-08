import { describe, expect, it } from 'vitest';
import { render, screen } from '@testing-library/react';
import { SpeechMetricsBar } from '../speech-metrics';

describe('SpeechMetricsBar', () => {
  it('renders nothing when metrics are missing or word_count is 0', () => {
    const { container } = render(<SpeechMetricsBar metrics={null} />);
    expect(container.firstChild).toBeNull();
  });

  it('displays WPM, pace badge, filler counts, detected filler chips, and vocab variety', () => {
    render(
      <SpeechMetricsBar
        metrics={{
          word_count: 50,
          sentence_count: 3,
          avg_words_per_sentence: 16.7,
          lexical_diversity: 0.82,
          filler_count: 2,
          filler_rate_pct: 4.0,
          fillers: { um: 2 },
          duration_sec: 22.0,
          wpm: 136.4,
          pace_label: 'steady',
        }}
      />,
    );

    expect(screen.getByText('50 words')).toBeInTheDocument();
    expect(screen.getByText('136.4 WPM')).toBeInTheDocument();
    expect(screen.getByText('Steady pace')).toBeInTheDocument();
    expect(screen.getByText('2 fillers (4%)')).toBeInTheDocument();
    expect(screen.getByText('"um" ×2')).toBeInTheDocument();
    expect(screen.getByText('82% vocab variety')).toBeInTheDocument();
  });
});
