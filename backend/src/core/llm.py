from functools import lru_cache
import os

from dotenv import load_dotenv
from fastapi import Depends, Header
from langchain_google_genai import ChatGoogleGenerativeAI

from src.core.errors import MissingApiKeyError

load_dotenv()

DEFAULT_MAX_OUTPUT_TOKENS = 512
MAX_ALLOWED_OUTPUT_TOKENS = 1024


def get_max_output_tokens() -> int:
    raw = os.getenv("MAX_OUTPUT_TOKENS", str(DEFAULT_MAX_OUTPUT_TOKENS)).strip()
    try:
        parsed = int(raw)
    except ValueError:
        return DEFAULT_MAX_OUTPUT_TOKENS
    return max(64, min(parsed, MAX_ALLOWED_OUTPUT_TOKENS))


def is_user_api_key_required() -> bool:
    """When true, server-side GOOGLE_API_KEY fallback is disabled so users must supply their own key."""
    return os.getenv("REQUIRE_USER_API_KEY", "false").strip().lower() in {"1", "true", "yes"}


@lru_cache(maxsize=1)
def _get_default_llm_model(api_key: str, max_output_tokens: int) -> ChatGoogleGenerativeAI:
    return ChatGoogleGenerativeAI(
        model="gemini-2.5-flash",
        temperature=0.7,
        max_output_tokens=max_output_tokens,
        google_api_key=api_key,
    )


def create_llm_model(user_api_key: str | None = None) -> ChatGoogleGenerativeAI:
    """Framework-agnostic LLM factory used by both FastAPI and the MCP server.

    User-supplied API keys are never cached in RAM across requests, and output
    tokens are strictly capped to prevent prompt-injection token drain.
    """
    max_tokens = get_max_output_tokens()
    cleaned = (user_api_key or "").strip()
    if cleaned:
        return ChatGoogleGenerativeAI(
            model="gemini-2.5-flash",
            temperature=0.7,
            max_output_tokens=max_tokens,
            google_api_key=cleaned,
        )

    if is_user_api_key_required():
        raise MissingApiKeyError(
            "An API key is required. Please add your Google Gemini API key on the Settings page."
        )

    server_key = os.getenv("GOOGLE_API_KEY", "").strip()
    if not server_key:
        raise MissingApiKeyError()
    return _get_default_llm_model(server_key, max_tokens)


def _resolve_api_key_header(x_api_key: str | None = Header(default=None)) -> str | None:
    return x_api_key


def get_llm_model_dep(
    x_api_key: str | None = Depends(_resolve_api_key_header),
) -> ChatGoogleGenerativeAI:
    return create_llm_model(x_api_key)
