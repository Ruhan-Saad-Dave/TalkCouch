# TalkCouch — Architecture & Workflow

System design, request lifecycle, security model, and architectural tradeoffs behind TalkCouch v2.

---

## Table of Contents

1. [Overall Architecture](#1-overall-architecture)
2. [Backend Layer Structure & Domain Errors](#2-backend-layer-structure--domain-errors)
3. [BYOK LLM Setup & Zero-Retention Security](#3-byok-llm-setup--zero-retention-security)
4. [Question Generation & Personalization](#4-question-generation--personalization)
5. [Audio Pipeline & Speech Analytics](#5-audio-pipeline--speech-analytics)
6. [Streaming Architecture (NDJSON)](#6-streaming-architecture-ndjson)
7. [Interactive Training Modes (Interview, Debate, Roleplay)](#7-interactive-training-modes-interview-debate-roleplay)
8. [Deterministic Evaluations (Jumble & Speech)](#8-deterministic-evaluations-jumble--speech)
9. [Dual-Transport MCP Server & Hybrid Agent Skills](#9-dual-transport-mcp-server--hybrid-agent-skills)
10. [Client-Side History & Progress Dashboard](#10-client-side-history--progress-dashboard)
11. [Docker & Security Headers](#11-docker--security-headers)
12. [Key Design Decisions & Tradeoffs](#12-key-design-decisions--tradeoffs)

---

## 1. Overall Architecture

TalkCouch separates thin protocol adapters (FastAPI REST, FastAPI Streamable HTTP MCP, and local `stdio` MCP) from a shared, framework-agnostic service layer:

```mermaid
flowchart TB
    Web["Browser (React + TypeScript SPA)"] -->|"REST + Multipart Audio"| REST["FastAPI REST (/api/*, /health)"]
    REST -->|"NDJSON Stream (answer + metrics + tokens)"| Web

    Agents["AI Agents (Claude Code, Cursor, Codex, Antigravity)"] -->|"Streamable HTTP"| MCP_HTTP["FastAPI Mount (/mcp)"]
    Agents -->|"Local stdio"| MCP_STDIO["talkcouch-mcp CLI"]
    Agents --> Skills["Hybrid Agent Skills (skills/*/SKILL.md)"]
    Skills -. "optional MCP upgrade" .-> MCP_STDIO

    REST --> Services["Shared Domain & Services (services/v2)"]
    MCP_HTTP --> Services
    MCP_STDIO --> Services

    Services --> Analytics["Deterministic Speech Analytics\n(WPM, fillers, diversity, word diff)"]
    Services --> LLM["Ephemeral BYOK Gemini 2.5 Flash"]
    Services --> Media["pydub + Google STT + Multi-Accent gTTS"]
```

All AI calls, speech-to-text transcoding, and text-to-speech generation live strictly on the backend or inside local MCP/skill tooling — the browser never holds server secrets.

---

## 2. Backend Layer Structure & Domain Errors

```text
backend/src/
├── api/v1/          HTTP adapters — routing, multipart/JSON validation, StreamingResponse
├── mcp/             MCP adapters  — FastMCP tools/prompts (stdio + Streamable HTTP)
├── services/v2/     Business logic — prompts, analytics, orchestration, streaming
└── core/            Infrastructure — BYOK LLM factory, STT/TTS I/O, domain errors
```

| Layer | Responsibilities | Isolated From |
|-------|------------------|---------------|
| **API (`api/v1`)** | HTTP routing, 10 MB upload guard, NDJSON streaming | Gemini SDK, pydub internals |
| **MCP (`mcp`)** | Tool/prompt registration, `stdio` & `/mcp` transports | HTTP status codes, React UI |
| **Services (`services/v2`)** | Exercise workflows, speech analytics, scoring | FastAPI / MCP transport details |
| **Core (`core`)** | Ephemeral LLM clients, STT/TTS I/O, `DomainError` types | Exercise business rules |

### Framework-Agnostic Domain Errors (`src/core/errors.py`)
Core and service layers raise typed domain exceptions (`MissingApiKeyError`, `InvalidApiKeyError`, `RateLimitError`, `AudioValidationError`, `UpstreamServiceError`). FastAPI maps them to structured JSON responses via `@app.exception_handler(DomainError)`, while MCP tools catch `DomainError` and return structured error payloads without crashing the agent session.

---

## 3. BYOK LLM Setup & Zero-Retention Security

**File:** `backend/src/core/llm.py`

```python
def create_llm_model(user_api_key: str | None = None) -> ChatGoogleGenerativeAI:
    cleaned = (user_api_key or "").strip()
    if cleaned:
        return ChatGoogleGenerativeAI(
            model="gemini-2.5-flash",
            temperature=0.7,
            google_api_key=cleaned,
        )
    if is_user_api_key_required():
        raise MissingApiKeyError(...)
    ...
```

### Key Security Controls
- **Zero server-side retention of user keys:** User-supplied `X-Api-Key` headers instantiate an ephemeral `ChatGoogleGenerativeAI` client scoped strictly to that single request — never cached in process RAM, logged, or persisted to disk.
- **Public demo quota lock (`REQUIRE_USER_API_KEY=true`):** Disables server-side `GOOGLE_API_KEY` fallback completely on public deployments so visitors cannot drain the host's Gemini quota.
- **Browser storage privacy (`frontend/src/lib/apiKey.ts`):** Defaults to `sessionStorage` (wiped automatically when the tab closes), with an explicit opt-in checkbox to persist across browser restarts in `localStorage`.
- **Sanitized logging & auth errors (`llm_service.py`):** Logs only exception class names (never raw SDK payloads, keys, or transcripts) and maps invalid-key failures (`Unauthenticated`, `PermissionDenied`, `InvalidArgument`) to HTTP `401`.
- **Prompt-Injection Defense in Depth (`core/guardrails.py` & `core/llm.py`):**
  - **Hard resource caps:** Enforces `MAX_OUTPUT_TOKENS` (default `512`, max `1024`) on Gemini, `2,000` chars on exercise prompts, `4,000` chars on user responses, and `20` turns on roleplay history.
  - **Pre-LLM deterministic filter:** Detects blatant instruction-override and system-prompt extraction attempts before calling Gemini, short-circuiting with a zero-token refusal (`0` LLM tokens spent) or HTTP `400` on tampered exercise prompts.
  - **Structural XML isolation:** Escapes `<`/`>` inside untrusted inputs and wraps them in `<exercise_prompt>`, `<untrusted_user_response>`, and `<conversation_history>` tags paired with hardened system-prompt instruction hierarchy.

### System Prompts
Every LLM call separates behavior from task content via `SystemMessage` + `HumanMessage`:
- **Question generation (`_QUESTION_SYSTEM`):** Output strictly what is requested with no preamble.
- **Coaching evaluation (`_EVALUATION_SYSTEM`):** Concise 3–5 bullet coaching critique with bolded key terms and 1–10 rubric scores.
- **Interactive sparring (`_INTERACTION_SYSTEM`):** In-character 2–4 sentence replies for Debate counter-arguments and Multi-Turn Roleplay.

---

## 4. Question Generation & Personalization

All question endpoints accept optional personalization query parameters read from browser preferences (`frontend/src/lib/preferences.ts`):
- **`difficulty`:** `beginner` | `intermediate` | `advanced` — adapts vocabulary, scenario complexity, and tradeoff depth across all 8 modules.
- **`accent`:** `us` (`com`), `uk` (`co.uk`), `in` (`co.in`), `au` (`com.au`) — mapped to `gTTS(tld=...)` on `/speech` and `/summary`.

TTS endpoints return `{ question, audio }` with base64-encoded MP3 audio decoded client-side via `atob()` → `Uint8Array` → `Blob` → `URL.createObjectURL()`.

---

## 5. Audio Pipeline & Speech Analytics

### In-Memory STT Pipeline
1. Browser `MediaRecorder` captures microphone audio as WebM/Opus.
2. Frontend uploads `multipart/form-data` to `/api/evaluation/v1/*`.
3. `_validate_audio()` rejects empty files (`400`) and files exceeding **10 MB** (`413`) before touching `pydub`.
4. `SpeechService.speech_to_text_with_duration()` decodes WebM in memory (`io.BytesIO`), records exact clip duration (`len(audio_segment) / 1000.0`), normalizes volume, converts to mono WAV, adjusts for ambient noise, and transcribes via Google Speech Recognition.
5. STT finishes **before** `StreamingResponse` begins so audio errors still return proper HTTP `400`/`503` status codes.

### Deterministic Speech Analytics (`services/v2/analytics_service.py`)
Runs locally in pure Python with zero LLM calls on every spoken or typed evaluation:
- **WPM & Pace Classification:** `too_slow` (<110 WPM), `steady` (110–160 WPM), `fast` (161–185 WPM), `too_fast` (>185 WPM).
- **Filler-Word Detection:** Counts multi-word fillers first (`you know`, `sort of`, `kind of`, `i mean`) and strips them before counting single-word fillers (`um`, `uh`, `er`, `ah`, `like`, `actually`, `basically`, `literally`) so sub-words are never double-counted.
- **Vocabulary & Structure:** Word count, sentence count, average words per sentence, and lexical diversity (unique-to-total word ratio).

---

## 6. Streaming Architecture (NDJSON)

Streaming evaluation endpoints (`/jam`, `/scenario`, `/summary`, `/interview`, `/debate/evaluate`, `/roleplay/debrief`) return `StreamingResponse(..., media_type="application/x-ndjson")` emitting newline-delimited JSON events:

```json
{"type": "answer", "value": "Transcribed or typed user response"}
{"type": "metrics", "value": {"word_count": 42, "wpm": 134.5, "pace_label": "steady", "filler_count": 1, "filler_rate_pct": 2.4, "fillers": {"um": 1}, "lexical_diversity": 0.78}}
{"type": "token", "value": "- **Clarity (8/10):** "}
{"type": "token", "value": "Strong opening thesis..."}
{"type": "error", "value": "Invalid Google Gemini API key..."}
```

The frontend `readNdjsonStream()` async generator reads `response.body.getReader()`, buffers across arbitrary TCP chunk boundaries until `\n`, and updates transcript, analytics pills, and progressive Markdown UI in real time.

---

## 7. Interactive Training Modes (Interview, Debate, Roleplay)

All three v2 interactive modes support **both voice recording and typed input** and remain **100% stateless** on the backend (no database required):

- **Mock Interview (STAR Coach):** Generates role-tailored behavioral questions (`software_engineer`, `data_ai_engineer`, `product_manager`, `general`), streams 1–10 STAR scores (`Situation`, `Task`, `Action`, `Result`), speech analytics, and 1 realistic interviewer follow-up probe.
- **Debate & Counter-Argument (2 Rounds):** Assigns a stance (`For`/`Against`) on a motion. Round 1 submits the opening argument to `/debate/counter` and receives an in-character counter-argument targeting weak assumptions; Round 2 submits the rebuttal to `/debate/evaluate` for streaming persuasion/logic/rebuttal scoring.
- **Multi-Turn Workplace Roleplay:** Generates a structured JSON context (`scenario`, `persona`, `goal`, `opening_line`) for common scenarios (`deadline_negotiation`, `upset_stakeholder`, `architecture_pitch`, `salary_negotiation`). The frontend sends the accumulated turn history to `/roleplay/turn` on each reply and calls `/roleplay/debrief` when wrapping up.

---

## 8. Deterministic Evaluations (Jumble & Speech)

- **Jumble (`evaluate_jumble`):** Pure positional character accuracy + trimmed case-insensitive exact match (`is_exact`) with `min()` length-mismatch safety.
- **Speech (`evaluate_speech_detailed`):** Punctuation-stripped lowercase `difflib.SequenceMatcher` similarity percentage, plus word-level `get_opcodes()` diff returning exact `missed_words` and `extra_words`, paired with speech analytics.

---

## 9. Dual-Transport MCP Server & Hybrid Agent Skills

### MCP Server (`backend/src/mcp/`)
Built on `FastMCP(stateless_http=True, json_response=True, streamable_http_path="/")`:
- **Local `stdio` transport (`src/mcp/stdio.py`):** Invoked via `uv run talkcouch-mcp` for Claude Desktop, Cursor, Claude Code, and Antigravity.
- **Remote Streamable HTTP transport (`main.py`):** Mounted at `/mcp` with `FastMCP.session_manager.run()` wired into FastAPI's `lifespan`, extracting `X-Api-Key` per HTTP request via `ctx.request_context.request.headers`.
- **6 Tools & 3 Prompts:** 3 deterministic zero-API-key tools (`analyze_speech_transcript`, `score_pronunciation`, `score_jumble`), 3 BYOK coaching tools (`generate_practice_prompt`, `evaluate_communication`, `roleplay_next_turn`), and 3 reusable workflow prompts (`star_interview_drill`, `debate_sparring`, `workplace_roleplay`).

### Hybrid Agent Skills (`skills/`)
Self-contained `SKILL.md` packages (`talkcouch-interview-coach` and `talkcouch-communication-trainer`) with scoring rubrics (`references/`) and a zero-dependency stdlib Python script (`scripts/analyze_transcript.py`). They work standalone in any coding agent and automatically use TalkCouch MCP tools when connected.

---

## 10. Client-Side History & Progress Dashboard

`frontend/src/lib/history.ts` stores up to 50 completed sessions in `localStorage` (including `SpeechMetrics` snapshots). `HistoryPage.tsx` computes aggregate stats (total sessions, avg WPM, avg filler rate, total words practiced), renders a recent filler-rate trend chart, supports per-module filtering, and renders saved coaching feedback as formatted Markdown.

---

## 11. Docker & Security Headers

- **Backend Dockerfile:** `python:3.12-slim` + FFmpeg + `uv` (`uv sync --no-dev`), exposing port `8000` (REST API + `/health` + `/mcp`).
- **Frontend Dockerfile:** Multi-stage `node:22-alpine` build → `nginx:alpine` static serve with SPA fallback (`try_files $uri $uri/ /index.html`).
- **Pure-ASGI `SecurityHeadersMiddleware` (`backend/main.py`):** Attaches `Cache-Control: no-store`, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, and `Referrer-Policy: no-referrer` without buffering NDJSON or Streamable HTTP responses.

---

## 12. Key Design Decisions & Tradeoffs

### Stateless Architecture (No Database Yet)
Session history, preferences, and roleplay turn transcripts live in the browser (`localStorage` / React state), while user API keys default to `sessionStorage`. This eliminates server-side PII/secret storage liability and keeps deployment footprint minimal — at the tradeoff of per-browser history portability.

### Pure-ASGI Middleware over `BaseHTTPMiddleware`
Starlette's `BaseHTTPMiddleware` can interfere with streaming responses (NDJSON and MCP Streamable HTTP). Implementing `SecurityHeadersMiddleware` directly at the ASGI level injects security headers on `http.response.start` with zero body buffering.

### Pre-Stream STT & Mid-Stream Error Chunks
STT runs before `StreamingResponse` opens so malformed/oversized audio returns HTTP `400`/`413`/`503`. Once HTTP `200` headers flush, upstream LLM errors emit `{"type": "error", "value": "..."}` NDJSON chunks that the frontend displays cleanly.

### NDJSON Streaming over WebSockets
Feedback delivery is strictly unidirectional per request. Chunked HTTP NDJSON avoids WebSocket lifecycle management, heartbeats, and proxy complexity while staying trivial to test with `TestClient`.

### Ephemeral BYOK Clients over Global Key Caching
Caching user API keys in an in-memory `@lru_cache` would retain user secrets across requests in server RAM. Instantiating `ChatGoogleGenerativeAI` ephemerally for user-provided keys guarantees zero server retention, while `@lru_cache(maxsize=1)` is reserved strictly for the optional local server fallback key.
