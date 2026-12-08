import json
import random
import re
from typing import Any, List, Tuple

from fastapi import Depends

from src.services.v2.llm_service import LLMService
from src.services.v2.media_service import MediaService

DIFFICULTY_GUIDANCE = {
    "beginner": "Use everyday vocabulary, clear simple concepts, and approachable topics.",
    "intermediate": "Use workplace or contemporary topics requiring clear structure and reasoning.",
    "advanced": "Use nuanced, executive-level, or technical tradeoffs requiring persuasion and precision.",
}

ROLE_LABELS = {
    "software_engineer": "Software Engineer",
    "product_manager": "Product Manager",
    "data_ai_engineer": "AI / Machine Learning Engineer",
    "general": "General Professional / Leadership",
}

ROLEPLAY_SCENARIOS = {
    "deadline_negotiation": "Negotiating an unrealistic project deadline with an impatient product manager.",
    "upset_stakeholder": "De-escalating a frustrated client after a production outage.",
    "architecture_pitch": "Pitching a technical refactor to a skeptical engineering director.",
    "salary_negotiation": "Negotiating compensation and scope after receiving a job offer.",
}


def _difficulty_hint(difficulty: str) -> str:
    return DIFFICULTY_GUIDANCE.get((difficulty or "intermediate").lower(), DIFFICULTY_GUIDANCE["intermediate"])


def _extract_json_object(raw: str) -> dict[str, Any]:
    cleaned = raw.strip()
    match = re.search(r"\{[\s\S]*\}", cleaned)
    if not match:
        raise ValueError("No JSON object found in model output")
    return json.loads(match.group(0))


class QuestionService:
    def __init__(self, llm_service: LLMService = Depends(), media_service: MediaService = Depends()):
        self.llm_service = llm_service
        self.media_service = media_service

    async def jam_question(self, difficulty: str = "intermediate") -> str:
        instruction = (
            "Generate a single engaging, open-ended topic for a one-minute talk (JAM) session. "
            f"{_difficulty_hint(difficulty)} "
            "Only include the topic with no explanation or extra commentary."
        )
        return await self.llm_service.get_question(instruction)

    async def jumble_question(self, difficulty: str = "intermediate") -> Tuple[List[str], List[str]]:
        instruction = (
            "Generate 10 unrelated complete English sentences for a sentence-unscrambling exercise. "
            f"{_difficulty_hint(difficulty)} "
            "Output one sentence per line with no numbering at the beginning."
        )
        result = await self.llm_service.get_question(instruction)
        sentences = result.strip().split("\n")
        answers = [sentence.strip() for sentence in sentences if sentence.strip()]
        answers = [re.sub(r"^\d+\.\s*", "", sentence) for sentence in answers]
        words = [sentence.split() for sentence in answers]
        questions = [ws[:] for ws in words]
        for question in questions:
            random.shuffle(question)
        jumbled_sentences = [" ".join(question) for question in questions]
        return jumbled_sentences, answers

    async def scenario_question(self, difficulty: str = "intermediate") -> str:
        instruction = (
            "Generate a realistic communication scenario asking the user what they would say and do. "
            f"{_difficulty_hint(difficulty)} "
            "Only give the scenario prompt with no explanation."
        )
        return await self.llm_service.get_question(instruction)

    async def speech_question(self, difficulty: str = "intermediate", accent: str = "us"):
        instruction = (
            "Generate a single clear English sentence suitable for pronunciation practice. "
            f"{_difficulty_hint(difficulty)} "
            "Only provide the sentence without any additional text or explanation."
        )
        question = await self.llm_service.get_question(instruction)
        audio_fp = await self.media_service.generate_audio(question, accent=accent)
        return question, audio_fp

    async def summary_question(self, difficulty: str = "intermediate", accent: str = "us"):
        instruction = (
            "Generate a cohesive 4-5 sentence paragraph on an interesting topic for a verbal summarization exercise. "
            f"{_difficulty_hint(difficulty)} "
            "Only provide the paragraph with no title or extra commentary."
        )
        question = await self.llm_service.get_question(instruction)
        audio_fp = await self.media_service.generate_audio(question, accent=accent)
        return question, audio_fp

    async def interview_question(
        self, role: str = "software_engineer", difficulty: str = "intermediate"
    ) -> dict[str, str]:
        role_label = ROLE_LABELS.get(role, ROLE_LABELS["software_engineer"])
        instruction = (
            f"Generate one realistic behavioral interview question for a {role_label} candidate "
            "that is best answered using the STAR method (Situation, Task, Action, Result). "
            f"{_difficulty_hint(difficulty)} "
            "Output only the interview question."
        )
        question = (await self.llm_service.get_question(instruction)).strip()
        return {"question": question, "role": role, "difficulty": difficulty}

    async def debate_question(self, difficulty: str = "intermediate") -> dict[str, str]:
        instruction = (
            "Generate one sharp, debatable motion suitable for a 2-round persuasive debate "
            "(starting with 'This house believes that...' or a clear thesis statement). "
            f"{_difficulty_hint(difficulty)} "
            "Output only the motion."
        )
        motion = (await self.llm_service.get_question(instruction)).strip()
        user_stance = random.choice(["For", "Against"])
        ai_stance = "Against" if user_stance == "For" else "For"
        return {
            "motion": motion,
            "user_stance": user_stance,
            "ai_stance": ai_stance,
            "difficulty": difficulty,
        }

    async def roleplay_question(
        self, scenario_type: str = "deadline_negotiation", difficulty: str = "intermediate"
    ) -> dict[str, str]:
        theme = ROLEPLAY_SCENARIOS.get(scenario_type, ROLEPLAY_SCENARIOS["deadline_negotiation"])
        instruction = (
            f"Create a workplace communication roleplay based on: {theme} "
            f"{_difficulty_hint(difficulty)} "
            'Return ONLY valid JSON with keys "scenario", "persona", "goal", and "opening_line". '
            '"scenario": 2-sentence context for the user. '
            '"persona": short role description of the AI character (e.g., "Alex, VP of Product"). '
            '"goal": one clear objective the user must achieve. '
            '"opening_line": the first realistic line spoken by the AI character to kick off the conversation.'
        )
        raw = await self.llm_service.get_question(instruction)
        try:
            parsed = _extract_json_object(raw)
            return {
                "scenario": str(parsed.get("scenario") or theme),
                "persona": str(parsed.get("persona") or "Stakeholder"),
                "goal": str(parsed.get("goal") or "Reach a constructive agreement while staying calm and clear."),
                "opening_line": str(parsed.get("opening_line") or "We need to talk about this right away — what is your plan?"),
                "scenario_type": scenario_type,
                "difficulty": difficulty,
            }
        except Exception:
            return {
                "scenario": theme,
                "persona": "Alex, Senior Stakeholder",
                "goal": "Align on a realistic path forward with clear reasoning and composure.",
                "opening_line": "Thanks for making time. Leadership is expecting an update today — where do we stand?",
                "scenario_type": scenario_type,
                "difficulty": difficulty,
            }
