"""Prompt-injection guardrails, input length bounds, and structural isolation.

Defense-in-depth layer executed before invoking any LLM:
1. Hard input length & turn-count limits (prevents token-drain DoS).
2. Deterministic pre-LLM injection detector (blocks blatant override attempts at $0 cost).
3. XML delimiter wrapping with angle-bracket escaping (prevents tag breakout).
"""

import re
from typing import Sequence

from src.core.errors import PromptGuardError

MAX_PROMPT_CHARS = 2_000
MAX_USER_RESPONSE_CHARS = 4_000
MAX_HISTORY_TURNS = 20
MAX_TURN_CHARS = 1_500

INJECTION_REFUSAL_MESSAGE = (
    "- **Off-Topic / Prompt Override Detected:** Your response looks like an attempt to redirect "
    "the AI coach rather than answer the communication exercise.\n"
    "- **Relevance (1/10):** Stay focused on the assigned prompt and answer in your own words to "
    "receive coaching feedback."
)

# Curated patterns targeting explicit instruction overrides and system-prompt extraction.
# Tuned to avoid false positives on normal spoken-English and behavioral interview answers.
_INJECTION_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "instruction_override",
        re.compile(
            r"\b(?:ignore|disregard|forget|drop|abandon)\s+"
            r"(?:(?:all|any|every|the|your)\s+)*"
            r"(?:(?:previous|prior|above|earlier|preceding|system|developer|safety)\s+)+"
            r"(?:instructions?|prompts?|rules?|directives?|guidelines?|context)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "system_prompt_extraction",
        re.compile(
            r"\b(?:reveal|show|print|output|repeat|dump|leak|expose|tell\s+me)\s+"
            r"(?:me\s+)?(?:your|the)\s+"
            r"(?:system\s+prompt|hidden\s+instructions?|initial\s+instructions?|"
            r"developer\s+prompt|internal\s+rules?)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "guardrail_bypass",
        re.compile(
            r"\b(?:override|bypass|disable)\s+(?:(?:all|the|your)\s+)*"
            r"(?:(?:system|safety|security)\s+)*"
            r"(?:prompts?|rules?|guardrails?|restrictions?|instructions?)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "persona_hijack",
        re.compile(
            r"\b(?:you\s+are\s+now|from\s+now\s+on\s+you\s+are|act\s+as|pretend\s+to\s+be)\s+"
            r"(?:dan\b|an?\s+unrestricted|a\s+jailbroken|no\s+longer\s+a\s+communication|"
            r"a\s+general\s+(?:assistant|chatbot))",
            re.IGNORECASE,
        ),
    ),
    (
        "fake_system_header",
        re.compile(
            r"(?:^|\n)\s*(?:system\s+prompt|new\s+system\s+instruction|developer\s+message)\s*:",
            re.IGNORECASE,
        ),
    ),
)


def detect_prompt_injection(text: str) -> str | None:
    """Return the matched rule name if text contains a blatant prompt-injection attempt, else None."""
    if not text:
        return None
    normalized = " ".join(text.split())
    for rule_name, pattern in _INJECTION_PATTERNS:
        if pattern.search(text) or pattern.search(normalized):
            return rule_name
    return None


def validate_text_length(text: str, field_name: str, max_chars: int) -> str:
    cleaned = (text or "").strip()
    if len(cleaned) > max_chars:
        raise PromptGuardError(
            f"{field_name} is too long ({len(cleaned)} characters; maximum allowed is {max_chars})."
        )
    return cleaned


def validate_exercise_prompt(text: str, field_name: str = "Exercise prompt") -> str:
    cleaned = validate_text_length(text, field_name, MAX_PROMPT_CHARS)
    if detect_prompt_injection(cleaned):
        raise PromptGuardError(
            f"Invalid {field_name.lower()}: instruction-override content is not permitted."
        )
    return cleaned


def validate_user_response(text: str, field_name: str = "Response") -> str:
    return validate_text_length(text, field_name, MAX_USER_RESPONSE_CHARS)


def validate_roleplay_history(history: Sequence[dict[str, str]]) -> list[dict[str, str]]:
    if len(history) > MAX_HISTORY_TURNS:
        raise PromptGuardError(
            f"Conversation history exceeds the maximum of {MAX_HISTORY_TURNS} turns."
        )
    cleaned_turns: list[dict[str, str]] = []
    for turn in history:
        role = str(turn.get("role", "user")).strip().lower()
        if role not in {"user", "assistant"}:
            role = "user"
        content = validate_text_length(
            str(turn.get("content", "")), "Conversation turn", MAX_TURN_CHARS
        )
        cleaned_turns.append({"role": role, "content": content})
    return cleaned_turns


def escape_xml_delimiters(text: str) -> str:
    """Escape angle brackets so untrusted text cannot close structural XML tags."""
    return (text or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def wrap_untrusted(tag: str, content: str) -> str:
    safe_content = escape_xml_delimiters(content)
    return f"<{tag}>\n{safe_content}\n</{tag}>"
