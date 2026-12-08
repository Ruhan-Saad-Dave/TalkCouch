from fastapi import APIRouter, Depends, HTTPException, Query, status

from src.services.v2.question_service import QuestionService

question_app = APIRouter(
    prefix="/v1",
    tags=["questions/v1"],
)


@question_app.get("/jam", status_code=status.HTTP_200_OK)
async def get_jam_question(
    difficulty: str = Query(default="intermediate"),
    service: QuestionService = Depends(),
):
    question = await service.jam_question(difficulty=difficulty)
    if not question:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to generate question",
        )
    return {"question": question}


@question_app.get("/jumble", status_code=status.HTTP_200_OK)
async def get_jumble_question(
    difficulty: str = Query(default="intermediate"),
    service: QuestionService = Depends(),
):
    jumbled_sentences, answers = await service.jumble_question(difficulty=difficulty)
    if not jumbled_sentences or not answers:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to generate question",
        )
    return {"questions": jumbled_sentences, "answers": answers}


@question_app.get("/scenario", status_code=status.HTTP_200_OK)
async def get_scenario_question(
    difficulty: str = Query(default="intermediate"),
    service: QuestionService = Depends(),
):
    question = await service.scenario_question(difficulty=difficulty)
    if not question:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to generate question",
        )
    return {"question": question}


@question_app.get("/speech", status_code=status.HTTP_200_OK)
async def get_speech_question(
    difficulty: str = Query(default="intermediate"),
    accent: str = Query(default="us"),
    service: QuestionService = Depends(),
):
    question, audio_fp = await service.speech_question(difficulty=difficulty, accent=accent)
    if not question or not audio_fp:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to generate question",
        )
    return {"question": question, "audio": audio_fp.getvalue()}


@question_app.get("/summary", status_code=status.HTTP_200_OK)
async def get_summary_question(
    difficulty: str = Query(default="intermediate"),
    accent: str = Query(default="us"),
    service: QuestionService = Depends(),
):
    question, audio_fp = await service.summary_question(difficulty=difficulty, accent=accent)
    if not question or not audio_fp:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to generate question",
        )
    return {"question": question, "audio": audio_fp.getvalue()}


@question_app.get("/interview", status_code=status.HTTP_200_OK)
async def get_interview_question(
    role: str = Query(default="software_engineer"),
    difficulty: str = Query(default="intermediate"),
    service: QuestionService = Depends(),
):
    return await service.interview_question(role=role, difficulty=difficulty)


@question_app.get("/debate", status_code=status.HTTP_200_OK)
async def get_debate_question(
    difficulty: str = Query(default="intermediate"),
    service: QuestionService = Depends(),
):
    return await service.debate_question(difficulty=difficulty)


@question_app.get("/roleplay", status_code=status.HTTP_200_OK)
async def get_roleplay_question(
    scenario_type: str = Query(default="deadline_negotiation"),
    difficulty: str = Query(default="intermediate"),
    service: QuestionService = Depends(),
):
    return await service.roleplay_question(scenario_type=scenario_type, difficulty=difficulty)
