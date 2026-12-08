# TalkCouch Frontend

React 19 + TypeScript SPA for the TalkCouch communication training platform.

## Requirements

- Node.js v22+
- npm
- Backend API running at `http://localhost:8000` (or configured via `VITE_API_URL`)

## Setup

```bash
npm install
cp .env.example .env    # sets VITE_API_URL=http://localhost:8000
```

## Running

```bash
npm run dev      # development server at http://localhost:5173
npm test         # run Vitest + React Testing Library unit & component tests
npm run build    # strict TypeScript typecheck (tsc -b) + production Vite build
npm run preview  # preview production build locally
```

## Features

| Page | What it does |
|------|--------------|
| **JAM** | 60-second auto-stop countdown timer, voice recording, live Speech Analytics + streaming Gemini feedback |
| **Interview (STAR)** | Role selector (SWE, AI/ML, PM, Leadership), voice or typed answer, streaming 1–10 STAR scorecard + follow-up probe |
| **Debate** | Two-round assigned-stance debate (voice or text opening → AI counter-argument → rebuttal → judge critique) |
| **Roleplay** | Multi-turn workplace simulations (deadlines, upset client, architecture pitch, salary negotiation) + coaching debrief |
| **Jumble** | 10 shuffled sentences with colour-coded exact-match highlighting (`✓`/`✗`) and character accuracy |
| **Speech** | Multi-accent TTS playback, voice recording, pronunciation similarity %, missed-word highlights, and Speech Analytics |
| **Scenarios** | Real-life situation prompt with voice recording, Speech Analytics, and streaming feedback |
| **Summary** | Multi-accent TTS paragraph playback, verbal summary recording, Speech Analytics, and streaming feedback |
| **History & Progress** | Summary metrics (sessions, avg WPM, avg filler rate, words practiced), filler-rate trend chart, module filters, expandable Markdown cards |
| **Settings** | BYOK Gemini API key (`sessionStorage` default + opt-in `localStorage` + masked preview) and Difficulty & TTS Accent preferences |

## Project Structure

```text
frontend/
├── src/
│   ├── components/
│   │   ├── ui/                  # shadcn/ui primitives
│   │   ├── app-sidebar.tsx      # Navigation sidebar with active tab highlight
│   │   └── speech-metrics.tsx   # Reusable WPM, pace, filler-word, and vocab variety pills
│   ├── pages/
│   │   ├── JamPage.tsx
│   │   ├── InterviewPage.tsx
│   │   ├── DebatePage.tsx
│   │   ├── RoleplayPage.tsx
│   │   ├── JumblePage.tsx
│   │   ├── SpeechPage.tsx
│   │   ├── ScenarioPage.tsx
│   │   ├── SummaryPage.tsx
│   │   ├── HistoryPage.tsx      # Progress dashboard + session history
│   │   └── SettingsPage.tsx     # BYOK key privacy controls + difficulty/accent preferences
│   ├── services/
│   │   └── api.ts               # REST helpers + typed NDJSON ReadableStream reader
│   ├── lib/
│   │   ├── apiKey.ts            # sessionStorage-first BYOK key storage + masking
│   │   ├── preferences.ts       # Difficulty & TTS accent preferences
│   │   ├── history.ts           # localStorage session history (last 50 entries)
│   │   └── utils.ts             # shadcn cn() utility
│   ├── App.tsx                  # Full-width layout + sidebar routing
│   ├── Home.tsx                 # Landing overview
│   └── main.tsx                 # Entry point
├── nginx.conf                   # SPA routing for Docker deployment
├── Dockerfile                   # Multi-stage: node:22-alpine build → nginx:alpine serve
├── vite.config.ts               # Vite config + @ path alias
├── tsconfig.app.json            # Strict TypeScript config
└── .env.example                 # VITE_API_URL template
```

## Tech Stack

- **React 19** + **TypeScript** (strict mode)
- **Vite** + **Tailwind CSS v4** + **@tailwindcss/typography**
- **shadcn/ui** + **lucide-react**
- **react-markdown** (v10) for progressive streaming & saved coaching feedback

## API Communication

All requests go through `src/services/api.ts`:
- Reads `X-Api-Key` from `sessionStorage` (default) or opt-in `localStorage`.
- Automatically attaches `difficulty` and `accent` query parameters from user preferences.
- Consumes NDJSON evaluation streams (`answer`, `metrics`, `token`, `error` chunks) via Fetch `ReadableStream`.
- Surfaces backend `{ detail }` error messages cleanly across all modules.
