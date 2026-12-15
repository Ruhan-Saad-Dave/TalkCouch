"""TalkCouch MCP Server — exposes communication coaching & speech analytics tools.

Supports dual transport:
- Local stdio (`uv run talkcouch-mcp` or `python -m src.mcp.stdio`) for IDE/CLI agents
- Remote Streamable HTTP mounted at `/mcp` on the FastAPI app
"""

import os
from typing import Any, Literal

from mcp.server.fastmcp import Context, FastMCP
from mcp.server.transport_security import TransportSecuritySettings

from src.core.errors import DomainError
from src.core.guardrails import (
    INJECTION_REFUSAL_MESSAGE,
    detect_prompt_injection,
    validate_exercise_prompt,
    validate_user_response,
    wrap_untrusted,
)
from src.core.llm import create_llm_model
from src.core.speech import SpeechService
from src.services.v2.analytics_service import analyze_transcript, score_pronunciation_detail
from src.services.v2.evaluation_service import EvaluationService
from src.services.v2.llm_service import LLMService
from src.services.v2.media_service import MediaService
from src.services.v2.question_service import QuestionService


def _build_transport_security() -> TransportSecuritySettings:
    raw = os.getenv("MCP_ALLOWED_HOSTS", "").strip()
    if raw == "*":
        return TransportSecuritySettings(enable_dns_rebinding_protection=False)
    extra_hosts = [h.strip() for h in raw.split(",") if h.strip()]
    return TransportSecuritySettings(
        enable_dns_rebinding_protection=True,
        allowed_hosts=["localhost:*", "127.0.0.1:*", "testserver", *extra_hosts],
    )


mcp_server = FastMCP(
    name="TalkCouch",
    instructions=(
        "TalkCouch communication trainer tools. Use deterministic analytics tools "
        "(analyze_speech_transcript, score_pronunciation, score_jumble) with zero API keys, "
        "or LLM-powered coaching tools (generate_practice_prompt, evaluate_communication, "
        "roleplay_next_turn) with a Google Gemini API key."
    ),
    stateless_http=True,
    json_response=True,
    streamable_http_path="/",
    transport_security=_build_transport_security(),
)


def _extract_api_key(ctx: Context | None) -> str | None:
    if ctx is None:
        return None
    req_ctx = getattr(ctx, "request_context", None)
    request = getattr(req_ctx, "request", None)
    if request is not None and hasattr(request, "headers"):
        return request.headers.get("x-api-key")
    return None


def _build_services(ctx: Context | None) -> tuple[QuestionService, EvaluationService]:
    llm_model = create_llm_model(_extract_api_key(ctx))
    llm_service = LLMService(llm_model=llm_model)
    media_service = MediaService(speech_service=SpeechService())
    return (
        QuestionService(llm_service=llm_service, media_service=media_service),
        EvaluationService(llm_service=llm_service, media_service=media_service),
    )


# ── Deterministic Tools (Zero API Key Required) ────────────────────────────────


@mcp_server.tool()
def analyze_speech_transcript(
    transcript: str,
    duration_seconds: float | None = None,
) -> dict[str, Any]:
    """Analyze a spoken or written transcript for WPM pacing, filler words, and lexical diversity."""
    return analyze_transcript(transcript, duration_seconds=duration_seconds)


@mcp_server.tool()
def score_pronunciation(target_sentence: str, spoken_transcript: str) -> dict[str, Any]:
    """Compare a target sentence against a spoken transcript and return similarity score plus missed/extra words."""
    return score_pronunciation_detail(target_sentence, spoken_transcript)


@mcp_server.tool()
async def score_jumble(user_answers: list[str], correct_answers: list[str]) -> dict[str, Any]:
    """Grade unscrambled sentences against the reference answers with exact-match and character accuracy."""
    service = EvaluationService(llm_service=None, media_service=None)  # type: ignore[arg-type]
    score, total_score, accuracy, results = await service.evaluate_jumble(
        user_answers, correct_answers
    )
    return {
        "score": score,
        "total_score": total_score,
        "accuracy": round(accuracy, 2),
        "results": results,
    }


# ── LLM-Powered Coaching Tools ────────────────────────────────────────────────


@mcp_server.tool()
async def generate_practice_prompt(
    mode: Literal["jam", "interview", "debate", "scenario", "roleplay", "summary"] = "interview",
    difficulty: Literal["beginner", "intermediate", "advanced"] = "intermediate",
    role: str = "software_engineer",
    scenario_type: str = "deadline_negotiation",
    ctx: Context | None = None,
) -> dict[str, Any]:
    """Generate a tailored communication practice prompt (JAM, STAR Interview, Debate, Scenario, Roleplay, or Summary)."""
    try:
        q_service, _ = _build_services(ctx)
        if mode == "jam":
            return {"mode": mode, "difficulty": difficulty, "prompt": await q_service.jam_question(difficulty)}
        if mode == "interview":
            return {"mode": mode, **(await q_service.interview_question(role=role, difficulty=difficulty))}
        if mode == "debate":
            return {"mode": mode, **(await q_service.debate_question(difficulty=difficulty))}
        if mode == "scenario":
            return {"mode": mode, "difficulty": difficulty, "prompt": await q_service.scenario_question(difficulty)}
        if mode == "roleplay":
            return {
                "mode": mode,
                **(await q_service.roleplay_question(scenario_type=scenario_type, difficulty=difficulty)),
            }
        # summary (text-only for agent workflows)
        instruction = (
            "Generate a cohesive 4-5 sentence paragraph on an interesting topic for a summarization exercise. "
            "Only provide the paragraph with no title or commentary."
        )
        paragraph = await q_service.llm_service.get_question(instruction)
        return {"mode": mode, "difficulty": difficulty, "paragraph": paragraph}
    except DomainError as exc:
        return {"error": exc.detail, "status_code": exc.status_code}


@mcp_server.tool()
async def evaluate_communication(
    mode: Literal["jam", "interview", "debate", "scenario", "summary"],
    prompt: str,
    user_response: str,
    role: str = "software_engineer",
    duration_seconds: float | None = None,
    ctx: Context | None = None,
) -> dict[str, Any]:
    """Evaluate a communication response with deterministic speech analytics plus structured AI coaching feedback."""
    metrics = analyze_transcript(user_response, duration_seconds=duration_seconds)
    try:
        safe_prompt = validate_exercise_prompt(prompt, "Exercise prompt")
        safe_response = validate_user_response(user_response, "Response")
        if detect_prompt_injection(safe_response):
            return {
                "mode": mode,
                "metrics": metrics,
                "feedback": INJECTION_REFUSAL_MESSAGE,
                "blocked_by_guardrail": True,
            }

        _, e_service = _build_services(ctx)
        wrapped_prompt = wrap_untrusted("exercise_prompt", safe_prompt)
        wrapped_response = wrap_untrusted("untrusted_user_response", safe_response)
        if mode == "interview":
            eval_prompt = (
                f"Target role: {role}\nInterview question:\n{wrapped_prompt}\n\n"
                f"Candidate's answer:\n{wrapped_response}\n\n"
                "Score Situation, Task, Action, and Result from 1-10, suggest 2 quantified improvements, "
                "and end with one realistic follow-up question."
            )
        elif mode == "debate":
            eval_prompt = (
                f"Debate motion:\n{wrapped_prompt}\n\nArgument:\n{wrapped_response}\n\n"
                "Score Persuasion, Logic & Evidence, and Clarity from 1-10, and give one counter-argument to test their stance."
            )
        elif mode == "scenario":
            eval_prompt = (
                f"Scenario:\n{wrapped_prompt}\n\nUser response:\n{wrapped_response}\n\n"
                "Score Judgment, Clarity, and Tone from 1-10 with concrete phrasing improvements."
            )
        elif mode == "summary":
            eval_prompt = (
                f"Original text:\n{wrapped_prompt}\n\nUser summary:\n{wrapped_response}\n\n"
                "Score Accuracy, Conciseness, and Clarity from 1-10 and note any missed key point."
            )
        else:
            eval_prompt = (
                f"1-minute JAM topic:\n{wrapped_prompt}\n\nUser response:\n{wrapped_response}\n\n"
                "Score Clarity, Structure, and Delivery from 1-10 and suggest tighter phrasing."
            )
        feedback = await e_service.llm_service.get_evaluation(eval_prompt)
        return {"mode": mode, "metrics": metrics, "feedback": feedback}
    except DomainError as exc:
        return {"mode": mode, "metrics": metrics, "error": exc.detail, "status_code": exc.status_code}


@mcp_server.tool()
async def roleplay_next_turn(
    scenario: str,
    persona: str,
    history: list[dict[str, str]],
    user_message: str,
    ctx: Context | None = None,
) -> dict[str, Any]:
    """Advance a stateless multi-turn workplace roleplay conversation and analyze the user's latest message."""
    metrics = analyze_transcript(user_message)
    try:
        _, e_service = _build_services(ctx)
        reply = await e_service.generate_roleplay_turn(scenario, persona, history, user_message)
        return {"ai_reply": reply, "metrics": metrics}
    except DomainError as exc:
        return {"metrics": metrics, "error": exc.detail, "status_code": exc.status_code}


# ── Reusable MCP Prompts ──────────────────────────────────────────────────────


@mcp_server.prompt()
def star_interview_drill(role: str = "software_engineer", difficulty: str = "intermediate") -> str:
    """Kick off a structured STAR behavioral interview drill."""
    return (
        f"Run a behavioral interview drill for a {role} at {difficulty} difficulty. "
        "Ask one question at a time using `generate_practice_prompt(mode='interview')`, wait for my answer, "
        "then call `evaluate_communication(mode='interview')` to give STAR scores (1-10), filler-word analytics, "
        "and one realistic follow-up question."
    )


@mcp_server.prompt()
def debate_sparring(difficulty: str = "intermediate") -> str:
    """Kick off a 2-round persuasion & rebuttal debate session."""
    return (
        f"Start a 2-round debate at {difficulty} difficulty using `generate_practice_prompt(mode='debate')`. "
        "Wait for my opening argument, deliver a concise counter-argument challenging my weakest assumption, "
        "wait for my rebuttal, then score Persuasion, Logic, and Rebuttal Strength (1-10)."
    )


@mcp_server.prompt()
def workplace_roleplay(
    scenario_type: str = "deadline_negotiation", difficulty: str = "intermediate"
) -> str:
    """Kick off a 3-5 turn workplace communication roleplay."""
    return (
        f"Start a workplace roleplay ({scenario_type}, {difficulty}) using `generate_practice_prompt(mode='roleplay')`. "
        "Stay in character across 3-5 turns using `roleplay_next_turn`, then give a concise coaching debrief "
        "with Executive Presence, Clarity, and Persuasion scores (1-10)."
    )
