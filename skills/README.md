# TalkCouch Agent Skills Pack

Distribution-ready communication coaching skills built to the open [`SKILL.md`](https://agentskills.io) standard — compatible with **Claude Code**, **Cursor**, **Codex**, **Antigravity**, and skill marketplaces.

Each skill is **hybrid**:
- **Standalone (Zero Setup):** Works out of the box with structured rubrics (`references/`) and a zero-dependency pure-Python transcript analyzer (`scripts/analyze_transcript.py`).
- **MCP-Enhanced:** When paired with the **TalkCouch MCP Server** (`backend/src/mcp/`), skills automatically use TalkCouch's deterministic analytics, pronunciation diffing, prompt generator, and multi-turn roleplay tools.

## Included Skills

| Skill | Best For |
|-------|----------|
| [`talkcouch-interview-coach`](talkcouch-interview-coach/SKILL.md) | Behavioral STAR interview prep, quantified answer rewrites, filler-word analysis, and realistic follow-up probes |
| [`talkcouch-communication-trainer`](talkcouch-communication-trainer/SKILL.md) | Impromptu speaking (JAM / PREP), 2-round debate sparring, executive summarization, and multi-turn workplace roleplay |

## Quick Install

Copy either skill folder into your agent's skills directory:
- **Claude Code:** `~/.claude/skills/` or `<project>/.claude/skills/`
- **Cursor:** `~/.cursor/skills/` or `<project>/.cursor/skills/`
- **Antigravity:** `~/.gemini/antigravity/skills/` or `<project>/.agents/skills/`

## Optional: Connect the TalkCouch MCP Server

### Local `stdio` (IDE / Desktop Agents)
Add to your MCP client configuration (Claude Desktop, Cursor, Claude Code, Antigravity):

```json
{
  "mcpServers": {
    "talkcouch": {
      "command": "uv",
      "args": ["--directory", "/absolute/path/to/TalkCouch/backend", "run", "talkcouch-mcp"],
      "env": {
        "GOOGLE_API_KEY": "your_gemini_api_key_here"
      }
    }
  }
}
```

> **Tip:** Even without `GOOGLE_API_KEY`, the deterministic tools (`analyze_speech_transcript`, `score_pronunciation`, `score_jumble`) work completely offline and free.

### Remote Streamable HTTP
Connect directly to the hosted Streamable HTTP MCP endpoint (or `http://localhost:8000/mcp` when running locally):

```text
https://talkcouch-backend.onrender.com/mcp
```

Pass your personal key via the `X-Api-Key` header for AI coaching tools (never cached or stored on the server). Deterministic tools (`analyze_speech_transcript`, `score_pronunciation`, `score_jumble`) work with zero API key.
