import { useState, useRef } from 'react';
import Markdown from 'react-markdown';
import {
  getRoleplayQuestion,
  submitRoleplayTurn,
  streamRoleplayDebrief,
  type RoleplayMessage,
  type SpeechMetrics,
} from '../services/api';
import { saveEntry } from '../lib/history';
import { Button } from '@/components/ui/button';
import { Textarea } from '@/components/ui/textarea';
import { SpeechMetricsBar } from '@/components/speech-metrics';

const SCENARIO_TYPES = [
  { id: 'deadline_negotiation', label: 'Deadline Negotiation' },
  { id: 'upset_stakeholder', label: 'Upset Client' },
  { id: 'architecture_pitch', label: 'Architecture Pitch' },
  { id: 'salary_negotiation', label: 'Salary Negotiation' },
];

type RoleplaySession = {
  scenario: string;
  persona: string;
  goal: string;
};

export default function RoleplayPage() {
  const [scenarioType, setScenarioType] = useState('deadline_negotiation');
  const [session, setSession] = useState<RoleplaySession | null>(null);
  const [messages, setMessages] = useState<RoleplayMessage[]>([]);
  const [replyText, setReplyText] = useState('');
  const [loading, setLoading] = useState(false);
  const [sending, setSending] = useState(false);
  const [isRecording, setIsRecording] = useState(false);
  const [debriefing, setDebriefing] = useState(false);
  const [debriefMetrics, setDebriefMetrics] = useState<SpeechMetrics | null>(null);
  const [debriefFeedback, setDebriefFeedback] = useState('');
  const [error, setError] = useState<string | null>(null);

  const mediaRecorder = useRef<MediaRecorder | null>(null);
  const audioChunks = useRef<Blob[]>([]);

  const handleStartSession = async () => {
    setLoading(true);
    setError(null);
    setSession(null);
    setMessages([]);
    setReplyText('');
    setDebriefMetrics(null);
    setDebriefFeedback('');
    try {
      const data = await getRoleplayQuestion(scenarioType);
      setSession({ scenario: data.scenario, persona: data.persona, goal: data.goal });
      setMessages([{ role: 'assistant', content: data.opening_line }]);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not start roleplay.');
    } finally {
      setLoading(false);
    }
  };

  const sendTurn = async (input: Blob | string) => {
    if (!session) return;
    setSending(true);
    setError(null);
    try {
      const res = await submitRoleplayTurn(session.scenario, session.persona, messages, input);
      setMessages(prev => [
        ...prev,
        { role: 'user', content: res.user_answer },
        { role: 'assistant', content: res.ai_reply },
      ]);
      setReplyText('');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to send reply.');
    } finally {
      setSending(false);
    }
  };

  const handleFinishDebrief = async () => {
    if (!session || messages.length < 2) return;
    setDebriefing(true);
    setError(null);
    setDebriefMetrics(null);
    setDebriefFeedback('');

    let capturedMetrics: SpeechMetrics | undefined;
    let fullFeedback = '';

    try {
      for await (const chunk of streamRoleplayDebrief(
        session.scenario,
        session.persona,
        session.goal,
        messages,
      )) {
        if (chunk.type === 'metrics') {
          capturedMetrics = chunk.value;
          setDebriefMetrics(chunk.value);
        } else if (chunk.type === 'token') {
          fullFeedback += chunk.value;
          setDebriefFeedback(prev => prev + chunk.value);
        } else if (chunk.type === 'error') {
          setError(chunk.value);
          return;
        }
      }
      const userTranscript = messages
        .filter(m => m.role === 'user')
        .map(m => m.content)
        .join(' | ');
      saveEntry({
        feature: 'roleplay',
        question: `${session.persona}: ${session.scenario}`,
        userAnswer: userTranscript,
        feedback: fullFeedback,
        metrics: capturedMetrics,
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to generate coaching debrief.');
    } finally {
      setDebriefing(false);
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
      void sendTurn(blob);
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

  const userTurnsCount = messages.filter(m => m.role === 'user').length;

  return (
    <div>
      <h1 className="text-2xl font-bold">Workplace Roleplay</h1>
      <p className="text-gray-600 mb-4">
        Practice high-stakes multi-turn conversations and get a coaching debrief when you wrap up.
      </p>

      <div className="flex flex-wrap gap-2 mb-4">
        {SCENARIO_TYPES.map((s) => (
          <Button
            key={s.id}
            size="sm"
            variant={scenarioType === s.id ? 'default' : 'outline'}
            onClick={() => setScenarioType(s.id)}
            disabled={loading || sending || isRecording}
          >
            {s.label}
          </Button>
        ))}
      </div>

      <Button onClick={handleStartSession} disabled={loading || isRecording}>
        {loading ? 'Setting Up Roleplay...' : 'Start Roleplay'}
      </Button>

      {error && <p className="text-red-500 mt-4">{error}</p>}

      {session && (
        <div className="mt-6 space-y-4">
          <div className="p-4 bg-slate-100 rounded-md space-y-1 text-sm">
            <p><strong>Counterpart:</strong> {session.persona}</p>
            <p><strong>Context:</strong> {session.scenario}</p>
            <p><strong>Your Goal:</strong> {session.goal}</p>
          </div>

          <div className="space-y-3 border rounded-md p-4 bg-slate-50 max-h-96 overflow-y-auto">
            {messages.map((msg, idx) => (
              <div
                key={idx}
                className={`p-3 rounded-lg text-sm max-w-[85%] ${
                  msg.role === 'user'
                    ? 'ml-auto bg-slate-900 text-white'
                    : 'mr-auto bg-white border text-gray-800'
                }`}
              >
                <p className="text-[11px] font-semibold opacity-70 mb-1">
                  {msg.role === 'user' ? 'You' : session.persona}
                </p>
                <p>{msg.content}</p>
              </div>
            ))}
            {sending && (
              <p className="text-xs text-gray-500 animate-pulse">
                {session.persona} is responding...
              </p>
            )}
          </div>

          {!debriefFeedback && (
            <div className="space-y-3">
              <div className="flex flex-wrap items-center gap-2">
                {!isRecording ? (
                  <Button onClick={startRecording} disabled={sending || debriefing}>
                    Speak Reply
                  </Button>
                ) : (
                  <Button onClick={stopRecording} variant="destructive">
                    Stop &amp; Send Voice
                  </Button>
                )}
                {userTurnsCount >= 1 && (
                  <Button
                    variant="secondary"
                    onClick={handleFinishDebrief}
                    disabled={sending || debriefing || isRecording}
                  >
                    {debriefing ? 'Generating Debrief...' : 'Finish & Get Coaching Debrief'}
                  </Button>
                )}
              </div>

              <div className="flex gap-2">
                <Textarea
                  rows={2}
                  placeholder="Or type your response..."
                  value={replyText}
                  onChange={(e) => setReplyText(e.target.value)}
                  disabled={sending || debriefing || isRecording}
                />
                <Button
                  variant="outline"
                  onClick={() => void sendTurn(replyText)}
                  disabled={sending || debriefing || isRecording || !replyText.trim()}
                >
                  Send
                </Button>
              </div>
            </div>
          )}

          {(debriefFeedback || debriefing) && (
            <div className="p-4 bg-gray-100 rounded-md">
              <h2 className="text-lg font-semibold">Coaching Debrief</h2>
              <SpeechMetricsBar metrics={debriefMetrics} />
              {debriefFeedback && (
                <div className="prose prose-sm max-w-none mt-3">
                  <Markdown>{debriefFeedback}</Markdown>
                </div>
              )}
              {debriefing && (
                <p className="text-sm text-gray-400 mt-2 animate-pulse">Reviewing conversation...</p>
              )}
              {!debriefing && (
                <Button onClick={handleStartSession} className="mt-4">
                  Start Another Roleplay
                </Button>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
