import logging
from typing import AsyncGenerator

from fastapi import Depends, HTTPException, status
from google.api_core.exceptions import (
    InvalidArgument,
    PermissionDenied,
    ResourceExhausted,
    Unauthenticated,
)
from langchain_core.messages import HumanMessage, SystemMessage

from src.core.llm import get_llm_model_dep

logger = logging.getLogger(__name__)

_QUESTION_SYSTEM = (
    "You are a communication practice assistant. "
    "Output exactly what is requested with no preamble, explanation, or extra commentary."
)

_EVALUATION_SYSTEM = (
    "You are a communication coach giving feedback on spoken English practice exercises. "
    "Be concise and constructive. Structure your response with 3-5 bullet points. "
    "Use **bold** for key terms only. Do not use single asterisks for italics."
)


def _is_invalid_key_error(exc: Exception) -> bool:
    if isinstance(exc, (Unauthenticated, PermissionDenied)):
        return True
    if isinstance(exc, InvalidArgument) and "api key" in str(exc).lower():
        return True
    return "api_key_invalid" in str(exc).lower() or "api key not valid" in str(exc).lower()


class LLMService:
    def __init__(self, llm_model=Depends(get_llm_model_dep)):
        self.llm_model = llm_model

    async def get_question(self, instruction: str) -> str:
        try:
            result = await self.llm_model.ainvoke([
                SystemMessage(content=_QUESTION_SYSTEM),
                HumanMessage(content=instruction),
            ])
            return result.content
        except ResourceExhausted:
            logger.warning("LLM request rate-limited (ResourceExhausted)")
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="The AI model is currently overloaded or rate-limited. Please try again later.",
            )
        except Exception as e:
            if _is_invalid_key_error(e):
                logger.warning("LLM request rejected due to invalid API key (%s)", type(e).__name__)
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Invalid Google Gemini API key. Please check your key on the Settings page.",
                )
            logger.error("Unexpected LLM error (%s)", type(e).__name__)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="An unexpected error occurred with the AI model. Please try again later.",
            )

    async def stream_feedback(self, prompt: str) -> AsyncGenerator[str, None]:
        async for chunk in self.llm_model.astream([
            SystemMessage(content=_EVALUATION_SYSTEM),
            HumanMessage(content=prompt),
        ]):
            yield chunk.content
