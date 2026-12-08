import { useState, useRef } from 'react';
import Markdown from 'react-markdown';
import {
  getDebateQuestion,
  submitDebateCounter,
  streamEvaluateDebate,
  type SpeechMetrics,
} from '../services/api';
import { saveEntry } from '../lib/history';
import { Button } from '@/components/ui/button';
import { Textarea } from '@/components/ui/textarea';
import { SpeechMetricsBar } from '@/components/speech-metrics';

type DebateMotion = {
  motion: string;
  user_stance: string;
  ai_stance: string;
};

export default function DebatePage() {
  const [debate, setDebate] = useState<DebateMotion | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Round 1
  const [openingInput, setOpeningInput] = useState('');
  const [openingAnswer, setOpeningAnswer] = useState<string | null>(null);
  const [openingMetrics, setOpeningMetrics] = useState<SpeechMetrics | null>(null);
  const [counterArgument, setCounterArgument] = useState<string | null>(null);
  const [submittingCounter, setSubmittingCounter] = useState(false);

  // Round 2
  const [rebuttalInput, setRebuttalInput] = useState('');
  const [rebuttalAnswer, setRebuttalAnswer] = useState<string | null>(null);
  const [rebuttalMetrics, setRebuttalMetrics] = useState<SpeechMetrics | null>(null);
  const [feedbackText, setFeedbackText] = useState('');
  const [evaluating, setEvaluating] = useState(false);

  const [recordingRound, setRecordingRound] = useState<1 | 2 | null>(null);
  const mediaRecorder = useRef<MediaRecorder | null>(null);
  const audioChunks = useRef<Blob[]>([]);

  const handleGetDebate = async () => {
    setLoading(true);
    setError(null);
    setDebate(null);
    setOpeningInput('');
    setOpeningAnswer(null);
    setOpeningMetrics(null);
    setCounterArgument(null);
    setRebuttalInput('');
    setRebuttalAnswer(null);
    setRebuttalMetrics(null);
    setFeedbackText('');
    try {
      const data = await getDebateQuestion();
      setDebate(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Something went wrong. Please try again.');
    } finally {
      setLoading(false);
    }
  };

  const handleOpeningSubmit = async (input: Blob | string) => {
    if (!debate) return;
    setSubmittingCounter(true);
    setError(null);
    try {
      const res = await submitDebateCounter(debate.motion, debate.user_stance, input);
      setOpeningAnswer(res.user_answer);
      setOpeningMetrics(res.metrics);
      setCounterArgument(res.counter_argument);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to generate counter-argument.');
    } finally {
      setSubmittingCounter(false);
    }
  };

  const handleRebuttalSubmit = async (input: Blob | string) => {
    if (!debate || !openingAnswer || !counterArgument) return;
    setEvaluating(true);
    setError(null);
    setRebuttalAnswer(null);
    setRebuttalMetrics(null);
    setFeedbackText('');

    let finalRebuttal = '';
    let capturedMetrics: SpeechMetrics | undefined;
    let fullFeedback = '';

    try {
      for await (const chunk of streamEvaluateDebate(
        debate.motion,
        debate.user_stance,
        openingAnswer,
        counterArgument,
        input,
      )) {
        if (chunk.type === 'answer') {
          finalRebuttal = chunk.value;
          setRebuttalAnswer(chunk.value);
        } else if (chunk.type === 'metrics') {
          capturedMetrics = chunk.value;
          setRebuttalMetrics(chunk.value);
        } else if (chunk.type === 'token') {
          fullFeedback += chunk.value;
          setFeedbackText(prev => prev + chunk.value);
        } else if (chunk.type === 'error') {
          setError(chunk.value);
          return;
        }
      }
      saveEntry({
        feature: 'debate',
        question: `[${debate.user_stance}] ${debate.motion}`,
        userAnswer: `${openingAnswer}\n\nRebuttal: ${finalRebuttal}`,
        feedback: fullFeedback,
        metrics: capturedMetrics,
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Evaluation failed. Please try again.');
    } finally {
      setEvaluating(false);
    }
  };

  const startRecording = async (round: 1 | 2) => {
    if (!navigator.mediaDevices?.getUserMedia) {
      setError("Your browser doesn't support audio recording.");
      return;
    }
    const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    mediaRecorder.current = new MediaRecorder(stream);
    mediaRecorder.current.ondataavailable = (e) => { audioChunks.current.push(e.data); };
    mediaRecorder.current.onstop = () => {
      const blob = new Blob(audioChunks.current, { type: 'audio/webm' });
      audioChunks.current = [];
      if (round === 1) {
        void handleOpeningSubmit(blob);
      } else {
        void handleRebuttalSubmit(blob);
      }
    };
    mediaRecorder.current.start();
    setRecordingRound(round);
    setError(null);
  };

  const stopRecording = () => {
    if (mediaRecorder.current && mediaRecorder.current.state !== 'inactive') {
      mediaRecorder.current.stop();
      mediaRecorder.current.stream.getTracks().forEach(t => t.stop());
      setRecordingRound(null);
    }
  };

  return (
    <div>
      <h1 className="text-2xl font-bold">Debate &amp; Counter-Argument</h1>
      <p className="text-gray-600 mb-4">
        Defend your assigned stance in two rounds: deliver an opening argument, face an AI counter-argument, then give your rebuttal.
      </p>

      <Button onClick={handleGetDebate} disabled={loading || recordingRound !== null}>
        {loading ? 'Generating Motion...' : 'New Debate Motion'}
      </Button>

      {error && <p className="text-red-500 mt-4">{error}</p>}

      {debate && (
        <div className="mt-6 space-y-6">
          <div className="p-4 bg-slate-100 rounded-md space-y-2">
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-xs font-semibold uppercase tracking-wide px-2.5 py-0.5 rounded-full bg-blue-100 text-blue-800">
                Your stance: {debate.user_stance}
              </span>
              <span className="text-xs font-semibold uppercase tracking-wide px-2.5 py-0.5 rounded-full bg-gray-200 text-gray-700">
                AI stance: {debate.ai_stance}
              </span>
            </div>
            <p className="text-lg font-medium">{debate.motion}</p>
          </div>

          {/* Round 1 */}
          {!counterArgument && (
            <div className="space-y-3 border rounded-md p-4">
              <h2 className="font-semibold">Round 1 — Opening Argument</h2>
              <div className="flex flex-wrap items-center gap-3">
                {recordingRound !== 1 ? (
                  <Button onClick={() => void startRecording(1)} disabled={submittingCounter}>
                    Record Opening
                  </Button>
                ) : (
                  <Button onClick={stopRecording} variant="destructive">
                    Stop &amp; Submit
                  </Button>
                )}
                <span className="text-xs text-gray-500">or type below</span>
              </div>
              <Textarea
                rows={3}
                placeholder={`Argue ${debate.user_stance} the motion...`}
                value={openingInput}
                onChange={(e) => setOpeningInput(e.target.value)}
                disabled={submittingCounter || recordingRound !== null}
              />
              <Button
                variant="outline"
                onClick={() => void handleOpeningSubmit(openingInput)}
                disabled={submittingCounter || recordingRound !== null || !openingInput.trim()}
              >
                {submittingCounter ? 'Waiting for Counter-Argument...' : 'Submit Opening Argument'}
              </Button>
            </div>
          )}

          {/* Counter-argument + Round 2 */}
          {openingAnswer && counterArgument && (
            <div className="space-y-4">
              <div className="p-4 bg-gray-50 border rounded-md">
                <p className="text-xs font-semibold text-gray-500 uppercase">Your Opening ({debate.user_stance})</p>
                <p className="mt-1 text-sm text-gray-800">{openingAnswer}</p>
                <SpeechMetricsBar metrics={openingMetrics} />
              </div>

              <div className="p-4 bg-amber-50 border border-amber-200 rounded-md">
                <p className="text-xs font-semibold text-amber-800 uppercase">
                  AI Counter-Argument ({debate.ai_stance})
                </p>
                <p className="mt-1 text-sm text-amber-950">{counterArgument}</p>
              </div>

              {!rebuttalAnswer && (
                <div className="space-y-3 border rounded-md p-4">
                  <h2 className="font-semibold">Round 2 — Your Rebuttal</h2>
                  <div className="flex flex-wrap items-center gap-3">
                    {recordingRound !== 2 ? (
                      <Button onClick={() => void startRecording(2)} disabled={evaluating}>
                        Record Rebuttal
                      </Button>
                    ) : (
                      <Button onClick={stopRecording} variant="destructive">
                        Stop &amp; Evaluate Debate
                      </Button>
                    )}
                    <span className="text-xs text-gray-500">or type below</span>
                  </div>
                  <Textarea
                    rows={3}
                    placeholder="Address the AI's counter-argument and reinforce your case..."
                    value={rebuttalInput}
                    onChange={(e) => setRebuttalInput(e.target.value)}
                    disabled={evaluating || recordingRound !== null}
                  />
                  <Button
                    variant="outline"
                    onClick={() => void handleRebuttalSubmit(rebuttalInput)}
                    disabled={evaluating || recordingRound !== null || !rebuttalInput.trim()}
                  >
                    {evaluating ? 'Scoring Debate...' : 'Submit Rebuttal'}
                  </Button>
                </div>
              )}
            </div>
          )}

          {rebuttalAnswer !== null && (
            <div className="p-4 bg-gray-100 rounded-md">
              <h3 className="font-semibold">Your Rebuttal:</h3>
              <p className="italic text-gray-700">"{rebuttalAnswer}"</p>
              <SpeechMetricsBar metrics={rebuttalMetrics} />
              {feedbackText && (
                <>
                  <h3 className="font-semibold mt-4">Judge&apos;s Critique:</h3>
                  <div className="prose prose-sm max-w-none mt-1">
                    <Markdown>{feedbackText}</Markdown>
                  </div>
                </>
              )}
              {evaluating && (
                <p className="text-sm text-gray-400 mt-2 animate-pulse">Generating debate scorecard...</p>
              )}
              {!evaluating && (
                <Button onClick={handleGetDebate} className="mt-4">
                  Try Another Motion
                </Button>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
