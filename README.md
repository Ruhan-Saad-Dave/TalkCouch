# TalkCouch

[![CI](https://github.com/Ruhan-Saad-Dave/TalkCouch/actions/workflows/ci.yml/badge.svg)](https://github.com/Ruhan-Saad-Dave/TalkCouch/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Live Demo](https://img.shields.io/badge/Live_Demo-Netlify-00C7B7?logo=netlify&logoColor=white)](https://talkcouch-app.netlify.app)

An AI-powered communication training platform — combining a **FastAPI + React web app**, a **dual-transport MCP server** (`stdio` + Streamable HTTP), and a **hybrid Agent Skills pack** (`SKILL.md`) to help users sharpen spoken English, behavioral interviews, persuasion, and workplace communication.

> **Live Demo:** https://talkcouch-app.netlify.app *(Bring Your Own Google Gemini API key via the **Settings** page — stored in browser `sessionStorage` by default and never cached or logged on the server; note that Render's free tier may take ~30s to wake on first request.)*
> **Backend API & Docs:** https://talkcouch-backend.onrender.com/docs · **Streamable HTTP MCP:** `https://talkcouch-backend.onrender.com/mcp`

## Screenshots

| Home Dashboard | Mock Interview (STAR + Speech Analytics) |
|---|---|
| ![Home Dashboard](docs/screenshots/home.png) | ![Mock Interview STAR](docs/screenshots/interview.png) |

| Debate & Counter-Argument | BYOK Privacy & Practice Preferences |
|---|---|
| ![Debate & Rebuttal](docs/screenshots/debate.png) | ![Settings & Preferences](docs/screenshots/settings.png) |

## Features

| Module | Description | Evaluation Method |
|--------|-------------|-------------------|
| **JAM (Just A Minute)** | Random topic with a 60-second auto-stop countdown timer | Audio STT + Speech Analytics → streaming Gemini feedback |
| **Mock Interview (STAR)** | Role-tailored behavioral questions (SWE, AI/ML, PM, Leadership) via voice or text | Speech Analytics → streaming 1–10 STAR rubric + follow-up probe |
| **Debate & Rebuttal** | Two-round debate with an assigned stance (`For`/`Against`) and AI counter-arguments | Speech Analytics → streaming persuasion & rebuttal critique |
| **Workplace Roleplay** | Multi-turn realistic simulations (deadlines, upset clients, pitches, salary negotiation) | Stateless turn history → streaming coaching debrief |
| **Jumble** | 10 shuffled sentences with per-sentence exact-match highlighting and accuracy scoring | Deterministic character & exact-match scoring |
| **Speech** | Multi-accent TTS sentence playback (`US`, `UK`, `IN`, `AU`) and pronunciation check | Audio STT → `difflib.SequenceMatcher` + missed-word diff |
| **Scenario** | Real-life communication scenario with spoken response evaluation | Audio STT + Speech Analytics → streaming Gemini feedback |
| **Summary** | Multi-accent TTS paragraph playback followed by verbal summarization | Audio STT + Speech Analytics → streaming Gemini feedback |
| **History & Progress** | Local progress dashboard (avg WPM, filler-word trend chart, module filters, expandable cards) | Client-side `localStorage` (last 50 sessions) |
| **Settings (BYOK)** | Personal Gemini API key (`sessionStorage` by default, zero server retention) + difficulty & accent preferences | Ephemeral `X-Api-Key` header per request |

## Architecture Highlights

```mermaid
flowchart LR
    UI["React + TypeScript SPA"] -->|"REST + Multipart Audio"| API["FastAPI (api/v1)"]
    Agents["AI Agents (Claude / Cursor / Codex)"] -->|"stdio / Streamable HTTP"| MCP["TalkCouch MCP Server"]
    API -->|"NDJSON Stream (answer + metrics + tokens)"| UI
    API --> SVC["Shared Services & Analytics"]
    MCP --> SVC
    SVC --> LLM["Ephemeral BYOK Gemini 2.5 Flash"]
    SVC --> STT["pydub + Google STT"]
    SVC --> TTS["Multi-Accent gTTS"]
```

- **Shared Domain Layer:** FastAPI REST routes, Streamable HTTP MCP (`/mcp`), and the local `stdio` MCP CLI (`talkcouch-mcp`) all invoke the same framework-agnostic services and deterministic speech analytics engine (WPM pacing, multi-word filler detection, lexical diversity).
- **Zero-Retention BYOK Privacy:** User-supplied `X-Api-Key` headers instantiate ephemeral per-request LLM clients (never cached in RAM, logged, or persisted to disk), stored in `sessionStorage` by default with an optional `REQUIRE_USER_API_KEY=true` server lock for public deployments.
- **Real-Time NDJSON Streaming:** Evaluation endpoints stream `answer`, deterministic `metrics`, and token-by-token coaching `token` chunks over FastAPI `StreamingResponse`, parsed via a typed Fetch `ReadableStream` async generator.
- **In-Memory Audio Pipeline & Guards:** Browser WebM recordings are validated (10 MB cap) and transcoded to normalized mono WAV in memory (`io.BytesIO` + `pydub`) before transcription, surfacing HTTP `400`/`413`/`503` errors before streaming starts.

For a detailed breakdown of system flows and architectural tradeoffs, see [ARCHITECTURE.md](ARCHITECTURE.md).

## MCP Server & Agent Skills

TalkCouch ships with both an **MCP server** and standalone/hybrid **`SKILL.md` skills** for Claude Code, Cursor, Codex, and Antigravity:

- **Deterministic MCP Tools (Zero API Key Required):** `analyze_speech_transcript`, `score_pronunciation`, `score_jumble`
- **AI Coaching MCP Tools:** `generate_practice_prompt`, `evaluate_communication`, `roleplay_next_turn`
- **Reusable MCP Prompts:** `star_interview_drill`, `debate_sparring`, `workplace_roleplay`
- **Hybrid Agent Skills (`skills/`):**
  - [`talkcouch-interview-coach`](skills/talkcouch-interview-coach/SKILL.md) — Behavioral STAR & technical explanation coach
  - [`talkcouch-communication-trainer`](skills/talkcouch-communication-trainer/SKILL.md) — JAM, Debate, Summary & Roleplay workflows

See [skills/README.md](skills/README.md) for local `stdio` (`uv run talkcouch-mcp`) and remote Streamable HTTP (`/mcp`) configuration snippets.

## Tech Stack

- **Backend & MCP:** Python 3.12, FastAPI, FastMCP (`mcp`), Uvicorn, LangChain, Google Gemini (`gemini-2.5-flash`), gTTS, SpeechRecognition, pydub, pytest
- **Frontend:** React 19, TypeScript, Vite, Tailwind CSS v4, shadcn/ui, react-markdown
- **Infrastructure:** Docker, Docker Compose, Nginx, GitHub Actions CI/CD, AWS (ECR, EC2, S3, CloudFront)

## Project Structure

```
TalkCouch/
├── backend/                # FastAPI server, shared services, MCP server (stdio + /mcp), tests
├── frontend/               # React + TypeScript + Vite SPA
├── skills/                 # Hybrid Agent Skills pack (SKILL.md + rubrics + stdlib analyzer)
├── deploy/                 # AWS deployment helper scripts (ECR, EC2, S3/CloudFront)
├── docs/screenshots/       # Application UI screenshots
├── .github/workflows/      # GitHub Actions CI (tests/build) and AWS CD pipelines
├── docker-compose.yml      # Full-stack local container setup
├── ARCHITECTURE.md         # System architecture, data flows, and design decisions
├── AWS_DEPLOY.md           # Step-by-step AWS deployment guide
└── LICENSE                 # MIT License
```

## Quick Start

### Prerequisites

- Python 3.12+, [`uv`](https://docs.astral.sh/uv/), and FFmpeg (for local backend runs)
- Node.js 22+ and npm (for local frontend runs)
- A [Google Gemini API key](https://aistudio.google.com/app/apikey) (configured in `backend/.env` or entered in the in-app **Settings** page)

### Option 1: Docker Compose (Recommended)

```bash
# Copy example env and add your Gemini API key
cp backend/.env.example backend/.env

# Build and start both services
docker compose up --build
```

- **Frontend:** `http://localhost:80`
- **Backend API:** `http://localhost:8000`
- **Health Check:** `http://localhost:8000/health`
- **Streamable HTTP MCP:** `http://localhost:8000/mcp`
- **Interactive API Docs (Swagger):** `http://localhost:8000/docs`

### Option 2: Local Development

**1. Start the Backend**

```bash
cd backend
uv sync
cp .env.example .env    # add GOOGLE_API_KEY
uv run uvicorn main:app --reload
```

**2. Start the Frontend**

```bash
cd frontend
npm install
cp .env.example .env    # sets VITE_API_URL=http://localhost:8000
npm run dev
```

Open `http://localhost:5173`.

## Running Tests

**Backend & MCP (27 unit, API, streaming, HTTP `/mcp`, and skill-script tests):**

```bash
cd backend
uv run pytest -v
```

**Frontend (11 Vitest + React Testing Library unit & component tests):**

```bash
cd frontend
npm test
```

## Documentation

- [Architecture & System Design](ARCHITECTURE.md)
- [Agent Skills & MCP Setup](skills/README.md)
- [Backend API Reference](backend/README.md)
- [Frontend Overview](frontend/README.md)
- [Docker Setup](backend/README.Docker.md)
- [AWS Deployment Guide](AWS_DEPLOY.md)

## License

This project is licensed under the [MIT License](LICENSE).
