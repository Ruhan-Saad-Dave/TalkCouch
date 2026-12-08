import { getApiKey } from '../lib/apiKey';
import { getPreferences } from '../lib/preferences';

const API_URL = import.meta.env.VITE_API_URL || '';

export type SpeechMetrics = {
  word_count: number;
  sentence_count: number;
  avg_words_per_sentence: number;
  lexical_diversity: number;
  filler_count: number;
  filler_rate_pct: number;
  fillers: Record<string, number>;
  duration_sec: number | null;
  wpm: number | null;
  pace_label: 'too_slow' | 'steady' | 'fast' | 'too_fast' | null;
};

export type StreamChunk =
  | { type: 'answer'; value: string }
  | { type: 'metrics'; value: SpeechMetrics }
  | { type: 'token'; value: string }
  | { type: 'error'; value: string };

export type RoleplayMessage = {
  role: 'assistant' | 'user';
  content: string;
};

function apiKeyHeader(): Record<string, string> {
  const key = getApiKey();
  return key ? { 'X-Api-Key': key } : {};
}

async function parseError(response: Response): Promise<string> {
  try {
    const body = await response.json();
    if (typeof body.detail === 'string') return body.detail;
    if (Array.isArray(body.detail)) return body.detail.map((e: { msg: string }) => e.msg).join(', ');
  } catch {
    // ignore parse failure
  }
  return `Request failed (HTTP ${response.status})`;
}

function appendAudioOrText(formData: FormData, input: Blob | string): void {
  if (typeof input === 'string') {
    formData.append('user_answer_text', input);
  } else {
    formData.append('user_answer_audio', input, 'recording.webm');
  }
}

// ── Question endpoints ─────────────────────────────────────────────────────────

export const getJamQuestion = async () => {
  const { difficulty } = getPreferences();
  const response = await fetch(
    `${API_URL}/api/questions/v1/jam?difficulty=${encodeURIComponent(difficulty)}`,
    { headers: apiKeyHeader() },
  );
  if (!response.ok) throw new Error(await parseError(response));
  return response.json();
};

export const getJumbleQuestion = async () => {
  const { difficulty } = getPreferences();
  const response = await fetch(
    `${API_URL}/api/questions/v1/jumble?difficulty=${encodeURIComponent(difficulty)}`,
    { headers: apiKeyHeader() },
  );
  if (!response.ok) throw new Error(await parseError(response));
  return response.json();
};

export const getScenarioQuestion = async () => {
  const { difficulty } = getPreferences();
  const response = await fetch(
    `${API_URL}/api/questions/v1/scenario?difficulty=${encodeURIComponent(difficulty)}`,
    { headers: apiKeyHeader() },
  );
  if (!response.ok) throw new Error(await parseError(response));
  return response.json();
};

export const getSpeechQuestion = async () => {
  const { difficulty, accent } = getPreferences();
  const params = new URLSearchParams({ difficulty, accent });
  const response = await fetch(`${API_URL}/api/questions/v1/speech?${params}`, {
    headers: apiKeyHeader(),
  });
  if (!response.ok) throw new Error(await parseError(response));
  return response.json();
};

export const getSummaryQuestion = async () => {
  const { difficulty, accent } = getPreferences();
  const params = new URLSearchParams({ difficulty, accent });
  const response = await fetch(`${API_URL}/api/questions/v1/summary?${params}`, {
    headers: apiKeyHeader(),
  });
  if (!response.ok) throw new Error(await parseError(response));
  return response.json();
};

export const getInterviewQuestion = async (role: string) => {
  const { difficulty } = getPreferences();
  const params = new URLSearchParams({ role, difficulty });
  const response = await fetch(`${API_URL}/api/questions/v1/interview?${params}`, {
    headers: apiKeyHeader(),
  });
  if (!response.ok) throw new Error(await parseError(response));
  return response.json() as Promise<{ question: string; role: string; difficulty: string }>;
};

export const getDebateQuestion = async () => {
  const { difficulty } = getPreferences();
  const params = new URLSearchParams({ difficulty });
  const response = await fetch(`${API_URL}/api/questions/v1/debate?${params}`, {
    headers: apiKeyHeader(),
  });
  if (!response.ok) throw new Error(await parseError(response));
  return response.json() as Promise<{
    motion: string;
    user_stance: string;
    ai_stance: string;
    difficulty: string;
  }>;
};

export const getRoleplayQuestion = async (scenarioType: string) => {
  const { difficulty } = getPreferences();
  const params = new URLSearchParams({ scenario_type: scenarioType, difficulty });
  const response = await fetch(`${API_URL}/api/questions/v1/roleplay?${params}`, {
    headers: apiKeyHeader(),
  });
  if (!response.ok) throw new Error(await parseError(response));
  return response.json() as Promise<{
    scenario: string;
    persona: string;
    goal: string;
    opening_line: string;
    scenario_type: string;
    difficulty: string;
  }>;
};

// ── Instant evaluation endpoints ───────────────────────────────────────────────

export const evaluateJumble = async (userAnswers: string[], correctAnswers: string[]) => {
  const response = await fetch(`${API_URL}/api/evaluation/v1/jumble`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', ...apiKeyHeader() },
    body: JSON.stringify({ user_answers: userAnswers, correct_answers: correctAnswers }),
  });
  if (!response.ok) throw new Error(await parseError(response));
  return response.json();
};

export const evaluateSpeech = async (question: string, audioBlob: Blob) => {
  const formData = new FormData();
  formData.append('question', question);
  formData.append('user_answer_audio', audioBlob, 'recording.webm');
  const response = await fetch(`${API_URL}/api/evaluation/v1/speech`, {
    method: 'POST',
    headers: apiKeyHeader(),
    body: formData,
  });
  if (!response.ok) throw new Error(await parseError(response));
  return response.json() as Promise<{
    user_answer: string;
    accuracy: string;
    missed_words?: string[];
    extra_words?: string[];
    metrics?: SpeechMetrics;
  }>;
};

export const submitDebateCounter = async (
  motion: string,
  userStance: string,
  input: Blob | string,
) => {
  const formData = new FormData();
  formData.append('motion', motion);
  formData.append('user_stance', userStance);
  appendAudioOrText(formData, input);
  const response = await fetch(`${API_URL}/api/evaluation/v1/debate/counter`, {
    method: 'POST',
    headers: apiKeyHeader(),
    body: formData,
  });
  if (!response.ok) throw new Error(await parseError(response));
  return response.json() as Promise<{
    user_answer: string;
    metrics: SpeechMetrics;
    counter_argument: string;
  }>;
};

export const submitRoleplayTurn = async (
  scenario: string,
  persona: string,
  history: RoleplayMessage[],
  input: Blob | string,
) => {
  const formData = new FormData();
  formData.append('scenario', scenario);
  formData.append('persona', persona);
  formData.append('history_json', JSON.stringify(history));
  appendAudioOrText(formData, input);
  const response = await fetch(`${API_URL}/api/evaluation/v1/roleplay/turn`, {
    method: 'POST',
    headers: apiKeyHeader(),
    body: formData,
  });
  if (!response.ok) throw new Error(await parseError(response));
  return response.json() as Promise<{
    user_answer: string;
    metrics: SpeechMetrics;
    ai_reply: string;
  }>;
};

// ── Streaming evaluation endpoints ────────────────────────────────────────────

async function* readNdjsonStream(response: Response): AsyncGenerator<StreamChunk> {
  if (!response.ok) throw new Error(await parseError(response));
  if (!response.body) throw new Error('No response body');

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = '';

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split('\n');
    buffer = lines.pop() ?? '';
    for (const line of lines) {
      if (line.trim()) yield JSON.parse(line) as StreamChunk;
    }
  }
  if (buffer.trim()) {
    yield JSON.parse(buffer) as StreamChunk;
  }
}

async function* streamEvaluate(url: string, formData: FormData): AsyncGenerator<StreamChunk> {
  const response = await fetch(url, { method: 'POST', headers: apiKeyHeader(), body: formData });
  yield* readNdjsonStream(response);
}

export const streamEvaluateJam = (question: string, audioBlob: Blob) => {
  const formData = new FormData();
  formData.append('question', question);
  formData.append('user_answer_audio', audioBlob, 'recording.webm');
  return streamEvaluate(`${API_URL}/api/evaluation/v1/jam`, formData);
};

export const streamEvaluateScenario = (scenario: string, audioBlob: Blob) => {
  const formData = new FormData();
  formData.append('scenario', scenario);
  formData.append('user_answer_audio', audioBlob, 'recording.webm');
  return streamEvaluate(`${API_URL}/api/evaluation/v1/scenario`, formData);
};

export const streamEvaluateSummary = (summaryQuestion: string, audioBlob: Blob) => {
  const formData = new FormData();
  formData.append('summary_question', summaryQuestion);
  formData.append('user_answer_audio', audioBlob, 'recording.webm');
  return streamEvaluate(`${API_URL}/api/evaluation/v1/summary`, formData);
};

export const streamEvaluateInterview = (question: string, role: string, input: Blob | string) => {
  const formData = new FormData();
  formData.append('question', question);
  formData.append('role', role);
  appendAudioOrText(formData, input);
  return streamEvaluate(`${API_URL}/api/evaluation/v1/interview`, formData);
};

export const streamEvaluateDebate = (
  motion: string,
  userStance: string,
  openingArgument: string,
  counterArgument: string,
  rebuttalInput: Blob | string,
) => {
  const formData = new FormData();
  formData.append('motion', motion);
  formData.append('user_stance', userStance);
  formData.append('opening_argument', openingArgument);
  formData.append('counter_argument', counterArgument);
  appendAudioOrText(formData, rebuttalInput);
  return streamEvaluate(`${API_URL}/api/evaluation/v1/debate/evaluate`, formData);
};

export async function* streamRoleplayDebrief(
  scenario: string,
  persona: string,
  goal: string,
  history: RoleplayMessage[],
): AsyncGenerator<StreamChunk> {
  const response = await fetch(`${API_URL}/api/evaluation/v1/roleplay/debrief`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', ...apiKeyHeader() },
    body: JSON.stringify({ scenario, persona, goal, history }),
  });
  yield* readNdjsonStream(response);
}
