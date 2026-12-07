# TalkCouch

[![CI](https://github.com/Ruhan-Saad-Dave/TalkCouch/actions/workflows/ci.yml/badge.svg)](https://github.com/Ruhan-Saad-Dave/TalkCouch/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

An AI-powered communication skills practice web application built to help users improve spoken English, pronunciation, vocabulary, and structured thinking through real-time interactive exercises.

## Screenshots

| Home Dashboard | Just a Minute (JAM) |
|---|---|
| ![Home Dashboard](docs/screenshots/home.png) | ![JAM Practice](docs/screenshots/jam.png) |

| Jumble Evaluation | API Key Settings (BYOK) |
|---|---|
| ![Jumble Evaluation](docs/screenshots/jumble.png) | ![Settings](docs/screenshots/settings.png) |

## Features

| Module | Description | Evaluation Method |
|--------|-------------|-------------------|
| **JAM (Just A Minute)** | Generates a random topic with a 60-second countdown timer that automatically stops recording | Audio STT → streaming Gemini feedback |
| **Jumble** | Generates 10 shuffled sentences to unscramble, with per-sentence exact-match highlighting and accuracy scoring | Deterministic character & exact-match scoring |
| **Scenario** | Presents a real-life communication scenario and evaluates the user's spoken response | Audio STT → streaming Gemini feedback |
| **Speech** | Reads a sentence aloud via TTS; the user repeats it back and receives a pronunciation similarity score | Audio STT → `difflib.SequenceMatcher` scoring |
| **Summary** | Reads a short paragraph aloud via TTS; the user summarizes it verbally for comprehension feedback | Audio STT → streaming Gemini feedback |
| **History** | Saves completed practice sessions locally in the browser with expandable cards for past answers and feedback | Client-side `localStorage` (last 50 sessions) |
| **Settings** | Lets users supply their own Google Gemini API key (stored locally in the browser and sent via `X-Api-Key`) | Bring-Your-Own-Key (BYOK) support |

## Architecture Highlights

```mermaid
flowchart LR
    UI["React + TypeScript SPA"] -->|"REST + Multipart Audio"| API["FastAPI (api/v1)"]
    API -->|"NDJSON Token Stream"| UI
    API --> SVC["Service Layer (services/v2)"]
    SVC --> LLM["Gemini 2.5 Flash (LangChain)"]
    SVC --> STT["pydub + Google STT"]
    SVC --> TTS["gTTS (Base64 MP3)"]
```

- **3-Layer FastAPI Backend:** Clean separation between API routing (`src/api/v1/`), business orchestration (`src/services/v2/`), and external I/O (`src/core/`), wired via FastAPI dependency injection.
- **Real-Time Streaming Feedback:** JAM, Scenario, and Summary evaluations stream token-by-token using LangChain's `astream` over FastAPI `StreamingResponse` (NDJSON), consumed by a typed Fetch `ReadableStream` async generator on the frontend.
- **In-Memory Audio Pipeline:** Browser WebM recordings are transcoded to normalized mono WAV in memory (`io.BytesIO` + `pydub`) before transcription, avoiding temporary disk writes and surfacing HTTP 400/503 errors before streaming begins.
- **Containerized & CI/CD Ready:** Multi-stage Docker builds (Node → nginx for the frontend, Python 3.12-slim + `uv` + FFmpeg for the backend) with an automated GitHub Actions deployment workflow for AWS (ECR + EC2 + S3 + CloudFront).

For a detailed breakdown of system flows and architectural tradeoffs, see [ARCHITECTURE.md](ARCHITECTURE.md).

## Tech Stack

- **Backend:** Python 3.12, FastAPI, Uvicorn, LangChain, Google Gemini (`gemini-2.5-flash`), gTTS, SpeechRecognition, pydub, pytest
- **Frontend:** React 19, TypeScript, Vite, Tailwind CSS v4, shadcn/ui, React Router, react-markdown
- **Infrastructure:** Docker, Docker Compose, Nginx, GitHub Actions, AWS (ECR, EC2, S3, CloudFront)

## Project Structure

```
TalkCouch/
├── backend/                # FastAPI server (question generation, STT/TTS, evaluation, tests)
├── frontend/               # React + TypeScript + Vite SPA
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
# Create backend/.env with your Gemini API key
echo "GOOGLE_API_KEY=your_gemini_api_key_here" > backend/.env

# Build and start both services
docker compose up --build
```

- **Frontend:** `http://localhost:80`
- **Backend API:** `http://localhost:8000`
- **Interactive API Docs (Swagger):** `http://localhost:8000/docs`

### Option 2: Local Development

**1. Start the Backend**

```bash
cd backend
uv sync
```

Create `backend/.env`:

```env
GOOGLE_API_KEY=your_gemini_api_key_here
```

Run the server:

```bash
uv run uvicorn main:app --reload
```

**2. Start the Frontend**

```bash
cd frontend
npm install
```

Create `frontend/.env`:

```env
VITE_API_URL=http://localhost:8000
```

Run the dev server:

```bash
npm run dev
```

Open `http://localhost:5173`.

## Running Tests

Backend unit tests cover Jumble and Speech evaluation logic using `pytest` and `pytest-asyncio` with mocked service dependencies:

```bash
cd backend
uv run pytest
```

## Documentation

- [Architecture & System Design](ARCHITECTURE.md)
- [Backend API Reference](backend/README.md)
- [Frontend Overview](frontend/README.md)
- [Docker Setup](backend/README.Docker.md)
- [AWS Deployment Guide](AWS_DEPLOY.md)

## License

This project is licensed under the [MIT License](LICENSE).
