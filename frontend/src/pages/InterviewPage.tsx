import { useState, useRef } from 'react';
import Markdown from 'react-markdown';
import {
  getInterviewQuestion,
  streamEvaluateInterview,
  type SpeechMetrics,
} from '../services/api';
import { saveEntry } from '../lib/history';
import { Button } from '@/components/ui/button';
import { Textarea } from '@/components/ui/textarea';
import { SpeechMetricsBar } from '@/components/speech-metrics';

const ROLES = [
  { id: 'software_engineer', label: 'Software Engineer' },
  { id: 'data_ai_engineer', label: 'AI / ML Engineer' },
  { id: 'product_manager', label: 'Product Manager' },
  { id: 'general', label: 'General Leadership' },
];

export default function InterviewPage() {
  const [role, setRole] = useState('software_engineer');
  const [question, setQuestion] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [isRecording, setIsRecording] = useState(false);
  const [typedAnswer, setTypedAnswer] = useState('');
  const [evaluating, setEvaluating] = useState(false);
  const [userAnswer, setUserAnswer] = useState<string | null>(null);
  const [metrics, setMetrics] = useState<SpeechMetrics | null>(null);
  const [feedbackText, setFeedbackText] = useState('');

  const mediaRecorder = useRef<MediaRecorder | null>(null);
  const audioChunks = useRef<Blob[]>([]);

  const handleGetQuestion = async () => {
    setLoading(true);
    setError(null);
    setQuestion(null);
    setUserAnswer(null);
    setMetrics(null);
    setFeedbackText('');
    setTypedAnswer('');
    try {
      const data = await getInterviewQuestion(role);
      setQuestion(data.question);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Something went wrong. Please try again.');
    } finally {
      setLoading(false);
    }
  };

  const runEvaluation = async (input: Blob | string) => {
    if (!question) return;
    setEvaluating(true);
    setError(null);
    setUserAnswer(null);
    setMetrics(null);
    setFeedbackText('');

    let transcribedAnswer = '';
    let capturedMetrics: SpeechMetrics | undefined;
    let fullFeedback = '';

    try {
      for await (const chunk of streamEvaluateInterview(question, role, input)) {
        if (chunk.type === 'answer') {
          transcribedAnswer = chunk.value;
          setUserAnswer(chunk.value);
        } else if (chunk.type === 'metrics') {
          capturedMetrics = chunk.value;
          setMetrics(chunk.value);
        } else if (chunk.type === 'token') {
          fullFeedback += chunk.value;
          setFeedbackText(prev => prev + chunk.value);
        } else if (chunk.type === 'error') {
          setError(chunk.value);
          return;
        }
      }
      saveEntry({
        feature: 'interview',
        question,
        userAnswer: transcribedAnswer,
        feedback: fullFeedback,
        metrics: capturedMetrics,
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Something went wrong. Please try again.');
    } finally {
      setEvaluating(false);
    }
  };

  const startRecording = async () => {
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
      void runEvaluation(blob);
    };
    mediaRecorder.current.start();
    setIsRecording(true);
    setError(null);
  };

  const stopRecording = () => {
    if (mediaRecorder.current && mediaRecorder.current.state !== 'inactive') {
      mediaRecorder.current.stop();
      mediaRecorder.current.stream.getTracks().forEach(t => t.stop());
      setIsRecording(false);
    }
  };

  return (
    <div>
      <h1 className="text-2xl font-bold">Mock Interview (STAR Coach)</h1>
      <p className="text-gray-600 mb-4">
        Practice structured behavioral answers scored against Situation, Task, Action, and Result.
      </p>

      <div className="flex flex-wrap gap-2 mb-4">
        {ROLES.map((r) => (
          <Button
            key={r.id}
            size="sm"
            variant={role === r.id ? 'default' : 'outline'}
            onClick={() => setRole(r.id)}
            disabled={loading || isRecording || evaluating}
          >
            {r.label}
          </Button>
        ))}
      </div>

      <Button onClick={handleGetQuestion} disabled={loading || isRecording}>
        {loading ? 'Generating Question...' : 'Get Interview Question'}
      </Button>

      {error && <p className="text-red-500 mt-4">{error}</p>}

      {question && (
        <div className="mt-6 space-y-4">
          <div>
            <h2 className="text-lg font-semibold mb-1">Interviewer Prompt</h2>
            <p className="text-base p-4 bg-slate-100 rounded-md">{question}</p>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            {!isRecording ? (
              <Button onClick={startRecording} disabled={evaluating}>
                Record Voice Answer
              </Button>
            ) : (
              <Button onClick={stopRecording} variant="destructive">
                Stop &amp; Evaluate
              </Button>
            )}
            <span className="text-xs text-gray-500">or type your STAR answer below</span>
          </div>

          <div className="space-y-2">
            <Textarea
              rows={4}
              placeholder="Situation... Task... Action... Result..."
              value={typedAnswer}
              onChange={(e) => setTypedAnswer(e.target.value)}
              disabled={evaluating || isRecording}
            />
            <Button
              variant="outline"
              onClick={() => void runEvaluation(typedAnswer)}
              disabled={evaluating || isRecording || !typedAnswer.trim()}
            >
              Submit Typed Answer
            </Button>
          </div>
        </div>
      )}

      {evaluating && !userAnswer && (
        <p className="mt-4 text-gray-500 animate-pulse">Analyzing your answer...</p>
      )}

      {userAnswer !== null && (
        <div className="mt-6">
          <h2 className="text-xl font-semibold mb-2">STAR Evaluation &amp; Follow-Up</h2>
          <div className="p-4 bg-gray-100 rounded-md">
            <h3 className="font-semibold">Your response:</h3>
            <p className="italic text-gray-700">"{userAnswer}"</p>
            <SpeechMetricsBar metrics={metrics} />
            {feedbackText && (
              <>
                <h3 className="font-semibold mt-4">Coach Feedback:</h3>
                <div className="prose prose-sm max-w-none mt-1">
                  <Markdown>{feedbackText}</Markdown>
                </div>
              </>
            )}
            {evaluating && (
              <p className="text-sm text-gray-400 mt-2 animate-pulse">Generating STAR scorecard...</p>
            )}
          </div>
          {!evaluating && (
            <Button onClick={handleGetQuestion} className="mt-4">
              Try Another Question
            </Button>
          )}
        </div>
      )}
    </div>
  );
}
