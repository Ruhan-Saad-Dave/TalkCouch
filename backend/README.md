# TalkCouch Backend & MCP Server

FastAPI backend and dual-transport MCP server (`stdio` + Streamable HTTP) powering TalkCouch's communication skills exercises, deterministic speech analytics, and streaming Gemini coaching evaluations.

## Requirements

- Python 3.12+
- [`uv`](https://docs.astral.sh/uv/) package manager
- A Google Gemini API key ([get one here](https://aistudio.google.com/app/apikey)) — passed via `.env` or per-request `X-Api-Key` header
- FFmpeg (required by `pydub` for WebM → WAV transcoding)

## Setup

```bash
# Install dependencies (including FastMCP & dev test tools)
uv sync

# Configure environment variables
cp .env.example .env
```

Environment variables (`.env.example`):

```env
GOOGLE_API_KEY=your_gemini_api_key_here
REQUIRE_USER_API_KEY=false   # Set to true on public deployments to disable server key fallback
CORS_ORIGINS=http://localhost:5173,http://localhost:80
```

## Running

### REST API + Streamable HTTP MCP Server

```bash
uv run uvicorn main:app --reload
```

- **API Base:** `http://localhost:8000`
- **Health Check:** `http://localhost:8000/health`
- **Streamable HTTP MCP:** `http://localhost:8000/mcp`
- **Swagger Docs:** `http://localhost:8000/docs`

### Local `stdio` MCP Server (for Claude Code, Cursor, Codex, Antigravity)

```bash
uv run talkcouch-mcp
```

## API Reference

All feature routes are prefixed with `/api`. Clients may pass a personal Gemini key via `X-Api-Key` (instantiated ephemerally per request; never cached, logged, or stored).

### Health — `GET /health`

Returns `{ "status": "ok", "requires_api_key": bool, "mcp_endpoint": "/mcp" }`.

### Questions — `GET /api/questions/v1/`

All endpoints accept `?difficulty=beginner|intermediate|advanced`. TTS endpoints (`/speech`, `/summary`) also accept `?accent=us|uk|in|au`.

| Endpoint | Query Params | Response |
|----------|--------------|----------|
| `GET /jam` | `difficulty` | `{ question }` |
| `GET /jumble` | `difficulty` | `{ questions: string[], answers: string[] }` |
| `GET /scenario` | `difficulty` | `{ question }` |
| `GET /speech` | `difficulty`, `accent` | `{ question, audio }` (base64 MP3) |
| `GET /summary` | `difficulty`, `accent` | `{ question, audio }` (base64 MP3) |
| `GET /interview` | `role`, `difficulty` | `{ question, role, difficulty }` |
| `GET /debate` | `difficulty` | `{ motion, user_stance, ai_stance, difficulty }` |
| `GET /roleplay` | `scenario_type`, `difficulty` | `{ scenario, persona, goal, opening_line, scenario_type, difficulty }` |

### Evaluation — `POST /api/evaluation/v1/`

Audio uploads accept `multipart/form-data` (max **10 MB**; empty returns `400`, oversized returns `413`). Interview, Debate, and Roleplay endpoints accept either `user_answer_audio` or `user_answer_text`.

| Endpoint | Input | Response |
|----------|-------|----------|
| `POST /jam` | form: `question`, `user_answer_audio` | `application/x-ndjson` stream (`answer`, `metrics`, `token`, `error`) |
| `POST /scenario` | form: `scenario`, `user_answer_audio` | `application/x-ndjson` stream (`answer`, `metrics`, `token`, `error`) |
| `POST /summary` | form: `summary_question`, `user_answer_audio` | `application/x-ndjson` stream (`answer`, `metrics`, `token`, `error`) |
| `POST /speech` | form: `question`, `user_answer_audio` | `{ user_answer, accuracy, missed_words, extra_words, metrics }` |
| `POST /jumble` | JSON: `{ user_answers, correct_answers }` | `{ score, total_score, accuracy, results }` |
| `POST /interview` | form: `question`, `role`, `user_answer_audio` \| `user_answer_text` | `application/x-ndjson` stream (`answer`, `metrics`, `token`, `error`) |
| `POST /debate/counter` | form: `motion`, `user_stance`, audio \| text | `{ user_answer, metrics, counter_argument }` |
| `POST /debate/evaluate` | form: `motion`, `user_stance`, `opening_argument`, `counter_argument`, audio \| text | `application/x-ndjson` stream (`answer`, `metrics`, `token`, `error`) |
| `POST /roleplay/turn` | form: `scenario`, `persona`, `history_json`, audio \| text | `{ user_answer, metrics, ai_reply }` |
| `POST /roleplay/debrief` | JSON: `{ scenario, persona, goal, history }` | `application/x-ndjson` stream (`metrics`, `token`, `error`) |

## MCP Tools & Prompts

| Tool / Prompt | API Key Required? | Purpose |
|---------------|-------------------|---------|
| `analyze_speech_transcript` | No | WPM pacing, multi/single-word filler counts, lexical diversity |
| `score_pronunciation` | No | Pronunciation similarity % + missed/extra word diff |
| `score_jumble` | No | Exact-match and character-level sentence scoring |
| `generate_practice_prompt` | Yes | Prompts for JAM, Interview, Debate, Scenario, Roleplay, Summary |
| `evaluate_communication` | Yes | Deterministic speech analytics + structured coaching rubric |
| `roleplay_next_turn` | Yes | Stateless multi-turn roleplay turn handler |
| Prompts: `star_interview_drill`, `debate_sparring`, `workplace_roleplay` | — | Reusable agent coaching workflows |

## Project Structure

```text
backend/
├── main.py                         # FastAPI app, SecurityHeadersMiddleware, CORS, /health, /mcp mount
├── pyproject.toml                  # Dependencies, hatchling config, talkcouch-mcp CLI script
├── .env.example                    # Configuration template
├── tests/
│   ├── test_evaluation_service.py  # Unit tests: Jumble & Speech evaluation logic (9 tests)
│   ├── test_analytics_service.py   # Unit tests: WPM, fillers, word diff, skill CLI script (5 tests)
│   ├── test_api_endpoints.py       # API & HTTP /mcp integration tests: security, guards, streaming, v2 modes (10 tests)
│   └── test_mcp_server.py          # MCP integration tests: tool/prompt registry & protocol call (3 tests)
└── src/
    ├── api/v1/
    │   ├── questions.py            # Question generation routes (8 modes)
    │   └── evaluation.py           # Evaluation, streaming, and audio guard routes
    ├── mcp/
    │   ├── server.py               # FastMCP server (6 tools + 3 prompts)
    │   └── stdio.py                # Local stdio CLI entrypoint
    ├── services/v2/
    │   ├── analytics_service.py    # Pure-Python WPM, filler detection, pronunciation diff
    │   ├── question_service.py     # Prompt generation + difficulty/accent handling
    │   ├── evaluation_service.py   # Streaming coaching, STAR/Debate/Roleplay orchestration
    │   ├── llm_service.py          # Gemini wrapper with sanitized logging & 401/503 mapping
    │   └── media_service.py        # Audio duration/STT + multi-accent TTS wrapper
    └── core/
        ├── errors.py               # Framework-agnostic DomainError hierarchy
        ├── llm.py                  # Ephemeral BYOK LLM client factory
        └── speech.py               # pydub + Google STT + multi-accent gTTS
```

## Testing

```bash
uv run pytest -v
```

All 27 unit, API integration, and MCP protocol tests run deterministically with zero external network calls or API keys required.

## Error Handling

All API errors return `{ "detail": "..." }` with security headers (`Cache-Control: no-store`, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`):

- `400` — Empty or unintelligible audio / malformed payload
- `401` — Missing or invalid Google Gemini API key
- `413` — Audio upload exceeds 10 MB limit
- `503` — Upstream Gemini rate limit (`ResourceExhausted`) or STT/TTS unavailable
- `500` — Unexpected internal error
