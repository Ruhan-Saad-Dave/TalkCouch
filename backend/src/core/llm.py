from functools import lru_cache
import os

from dotenv import load_dotenv
from fastapi import Depends, Header, HTTPException, status
from langchain_google_genai import ChatGoogleGenerativeAI

load_dotenv()


def is_user_api_key_required() -> bool:
    """When true, server-side GOOGLE_API_KEY fallback is disabled so users must supply their own key."""
    return os.getenv("REQUIRE_USER_API_KEY", "false").strip().lower() in {"1", "true", "yes"}


@lru_cache(maxsize=1)
def _get_default_llm_model(api_key: str) -> ChatGoogleGenerativeAI:
    return ChatGoogleGenerativeAI(
        model="gemini-2.5-flash",
        temperature=0.7,
        google_api_key=api_key,
    )


def _resolve_api_key(x_api_key: str | None = Header(default=None)) -> tuple[str, bool]:
    user_key = (x_api_key or "").strip()
    if user_key:
        return user_key, True

    if is_user_api_key_required():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="An API key is required. Please add your Google Gemini API key on the Settings page.",
        )

    server_key = os.getenv("GOOGLE_API_KEY", "").strip()
    if not server_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="No API key provided. Please add your Google Gemini API key on the Settings page.",
        )
    return server_key, False


def get_llm_model_dep(
    key_info: tuple[str, bool] = Depends(_resolve_api_key),
) -> ChatGoogleGenerativeAI:
    api_key, is_user_key = key_info
    # Never cache user-supplied API keys in process RAM across requests.
    if is_user_key:
        return ChatGoogleGenerativeAI(
            model="gemini-2.5-flash",
            temperature=0.7,
            google_api_key=api_key,
        )
    return _get_default_llm_model(api_key)
