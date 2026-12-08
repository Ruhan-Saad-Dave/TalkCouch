import io
import json
from typing import List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from src.services.v2.analytics_service import analyze_transcript
from src.services.v2.evaluation_service import EvaluationService

MAX_AUDIO_BYTES = 10 * 1024 * 1024  # 10 MB

evaluation_app = APIRouter(
    prefix="/v1",
    tags=["evaluation/v1"],
)


class JumbleRequest(BaseModel):
    user_answers: List[str]
    correct_answers: List[str]


class RoleplayMessage(BaseModel):
    role: str
    content: str


class RoleplayDebriefRequest(BaseModel):
    scenario: str
    persona: str
    goal: str
    history: List[RoleplayMessage]


def _validate_audio(audio_bytes: bytes) -> io.BytesIO:
    if not audio_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Audio recording is empty. Please record your response and try again.",
        )
    if len(audio_bytes) > MAX_AUDIO_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail="Audio file is too large (maximum 10 MB).",
        )
    return io.BytesIO(audio_bytes)


async def _resolve_audio_or_text(
    service: EvaluationService,
    user_answer_audio: Optional[UploadFile],
    user_answer_text: Optional[str],
) -> tuple[str, float | None]:
    if user_answer_text and user_answer_text.strip():
        return user_answer_text.strip(), None
    if user_answer_audio is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please provide either a voice recording or a typed response.",
        )
    audio_bytes = await user_answer_audio.read()
    return await service.transcribe_with_duration(_validate_audio(audio_bytes))


@evaluation_app.post("/jam", status_code=status.HTTP_200_OK)
async def evaluate_jam(
    question: str = Form(...),
    user_answer_audio: bytes = File(...),
    service: EvaluationService = Depends(),
):
    user_answer, duration_sec = await service.transcribe_with_duration(
        _validate_audio(user_answer_audio)
    )

    async def generate():
        async for chunk in service.stream_jam_feedback(
            question, user_answer, duration_sec=duration_sec
        ):
            yield chunk + "\n"

    return StreamingResponse(generate(), media_type="application/x-ndjson")


@evaluation_app.post("/scenario", status_code=status.HTTP_200_OK)
async def evaluate_scenario(
    scenario: str = Form(...),
    user_answer_audio: bytes = File(...),
    service: EvaluationService = Depends(),
):
    user_answer, duration_sec = await service.transcribe_with_duration(
        _validate_audio(user_answer_audio)
    )

    async def generate():
        async for chunk in service.stream_scenario_feedback(
            scenario, user_answer, duration_sec=duration_sec
        ):
            yield chunk + "\n"

    return StreamingResponse(generate(), media_type="application/x-ndjson")


@evaluation_app.post("/summary", status_code=status.HTTP_200_OK)
async def evaluate_summary(
    summary_question: str = Form(...),
    user_answer_audio: bytes = File(...),
    service: EvaluationService = Depends(),
):
    user_answer, duration_sec = await service.transcribe_with_duration(
        _validate_audio(user_answer_audio)
    )

    async def generate():
        async for chunk in service.stream_summary_feedback(
            summary_question, user_answer, duration_sec=duration_sec
        ):
            yield chunk + "\n"

    return StreamingResponse(generate(), media_type="application/x-ndjson")


@evaluation_app.post("/speech", status_code=status.HTTP_200_OK)
async def evaluate_speech(
    question: str = Form(...),
    user_answer_audio: bytes = File(...),
    service: EvaluationService = Depends(),
):
    return await service.evaluate_speech_detailed(question, _validate_audio(user_answer_audio))


@evaluation_app.post("/jumble", status_code=status.HTTP_200_OK)
async def evaluate_jumble(request: JumbleRequest, service: EvaluationService = Depends()):
    score, total_score, accuracy, results = await service.evaluate_jumble(
        request.user_answers, request.correct_answers
    )
    return {"score": score, "total_score": total_score, "accuracy": accuracy, "results": results}


@evaluation_app.post("/interview", status_code=status.HTTP_200_OK)
async def evaluate_interview(
    question: str = Form(...),
    role: str = Form("software_engineer"),
    user_answer_text: Optional[str] = Form(default=None),
    user_answer_audio: Optional[UploadFile] = File(default=None),
    service: EvaluationService = Depends(),
):
    user_answer, duration_sec = await _resolve_audio_or_text(
        service, user_answer_audio, user_answer_text
    )

    async def generate():
        async for chunk in service.stream_interview_feedback(
            question, user_answer, role=role, duration_sec=duration_sec
        ):
            yield chunk + "\n"

    return StreamingResponse(generate(), media_type="application/x-ndjson")


@evaluation_app.post("/debate/counter", status_code=status.HTTP_200_OK)
async def debate_counter(
    motion: str = Form(...),
    user_stance: str = Form(...),
    user_answer_text: Optional[str] = Form(default=None),
    user_answer_audio: Optional[UploadFile] = File(default=None),
    service: EvaluationService = Depends(),
):
    user_answer, duration_sec = await _resolve_audio_or_text(
        service, user_answer_audio, user_answer_text
    )
    counter_argument = await service.generate_debate_counter(motion, user_stance, user_answer)
    return {
        "user_answer": user_answer,
        "metrics": analyze_transcript(user_answer, duration_sec),
        "counter_argument": counter_argument,
    }


@evaluation_app.post("/debate/evaluate", status_code=status.HTTP_200_OK)
async def evaluate_debate(
    motion: str = Form(...),
    user_stance: str = Form(...),
    opening_argument: str = Form(...),
    counter_argument: str = Form(...),
    user_answer_text: Optional[str] = Form(default=None),
    user_answer_audio: Optional[UploadFile] = File(default=None),
    service: EvaluationService = Depends(),
):
    rebuttal, duration_sec = await _resolve_audio_or_text(
        service, user_answer_audio, user_answer_text
    )

    async def generate():
        async for chunk in service.stream_debate_feedback(
            motion,
            user_stance,
            opening_argument,
            counter_argument,
            rebuttal,
            duration_sec=duration_sec,
        ):
            yield chunk + "\n"

    return StreamingResponse(generate(), media_type="application/x-ndjson")


@evaluation_app.post("/roleplay/turn", status_code=status.HTTP_200_OK)
async def roleplay_turn(
    scenario: str = Form(...),
    persona: str = Form(...),
    history_json: str = Form("[]"),
    user_answer_text: Optional[str] = Form(default=None),
    user_answer_audio: Optional[UploadFile] = File(default=None),
    service: EvaluationService = Depends(),
):
    try:
        history = json.loads(history_json)
        if not isinstance(history, list):
            raise ValueError("history_json must be a JSON list")
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid conversation history format.",
        )

    user_answer, duration_sec = await _resolve_audio_or_text(
        service, user_answer_audio, user_answer_text
    )
    ai_reply = await service.generate_roleplay_turn(scenario, persona, history, user_answer)
    return {
        "user_answer": user_answer,
        "metrics": analyze_transcript(user_answer, duration_sec),
        "ai_reply": ai_reply,
    }


@evaluation_app.post("/roleplay/debrief", status_code=status.HTTP_200_OK)
async def roleplay_debrief(
    request: RoleplayDebriefRequest,
    service: EvaluationService = Depends(),
):
    history = [m.model_dump() for m in request.history]

    async def generate():
        async for chunk in service.stream_roleplay_debrief(
            request.scenario, request.persona, request.goal, history
        ):
            yield chunk + "\n"

    return StreamingResponse(generate(), media_type="application/x-ndjson")
