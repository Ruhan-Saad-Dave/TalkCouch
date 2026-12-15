import io
import json
import logging
from typing import Any, List

from fastapi import Depends

from src.core.errors import PromptGuardError
from src.core.guardrails import (
    INJECTION_REFUSAL_MESSAGE,
    detect_prompt_injection,
    validate_exercise_prompt,
    validate_roleplay_history,
    validate_user_response,
    wrap_untrusted,
)
from src.services.v2.analytics_service import analyze_transcript, score_pronunciation_detail
from src.services.v2.llm_service import LLMService, is_invalid_key_error
from src.services.v2.media_service import MediaService

logger = logging.getLogger(__name__)


def _stream_error_message(exc: Exception) -> str:
    if is_invalid_key_error(exc):
        return "Invalid Google Gemini API key. Please check your key on the Settings page."
    return "AI feedback failed. Please try again."


class EvaluationService:
    def __init__(self, llm_service: LLMService = Depends(), media_service: MediaService = Depends()):
        self.llm_service = llm_service
        self.media_service = media_service

    async def transcribe(self, audio: io.BytesIO) -> str:
        return await self.media_service.transcribe_audio(audio)

    async def transcribe_with_duration(self, audio: io.BytesIO) -> tuple[str, float | None]:
        if hasattr(self.media_service, "transcribe_audio_with_duration"):
            result = await self.media_service.transcribe_audio_with_duration(audio)
            if isinstance(result, tuple) and len(result) == 2:
                return result[0], result[1]
        text = await self.media_service.transcribe_audio(audio)
        return text, None

    async def _stream_prompt(
        self, prompt: str, user_answer: str | None, duration_sec: float | None = None
    ):
        if user_answer is not None:
            yield json.dumps({"type": "answer", "value": user_answer})
            yield json.dumps({"type": "metrics", "value": analyze_transcript(user_answer, duration_sec)})
            rule = detect_prompt_injection(user_answer)
            if rule:
                logger.warning("Blocked prompt injection in user response (rule=%s)", rule)
                yield json.dumps({"type": "token", "value": INJECTION_REFUSAL_MESSAGE})
                return
        try:
            async for token in self.llm_service.stream_feedback(prompt):
                if token:
                    yield json.dumps({"type": "token", "value": token})
        except Exception as exc:
            yield json.dumps({"type": "error", "value": _stream_error_message(exc)})

    # --- Streaming feedback generators (JAM, Scenario, Summary, Interview, Debate, Roleplay) ---

    async def stream_jam_feedback(
        self, question: str, user_answer: str, duration_sec: float | None = None
    ):
        safe_q = validate_exercise_prompt(question, "Topic")
        safe_a = validate_user_response(user_answer, "Spoken response")
        prompt = (
            "The user was asked to speak on the following one-minute JAM topic:\n"
            f"{wrap_untrusted('exercise_prompt', safe_q)}\n\n"
            "User's transcribed talk:\n"
            f"{wrap_untrusted('untrusted_user_response', safe_a)}\n\n"
            "Evaluate how well they covered the topic without hesitation or deviation. "
            "Include a brief 1-10 score for **Clarity**, **Structure**, and **Delivery**."
        )
        async for chunk in self._stream_prompt(prompt, safe_a, duration_sec):
            yield chunk

    async def stream_scenario_feedback(
        self, scenario: str, user_answer: str, duration_sec: float | None = None
    ):
        safe_q = validate_exercise_prompt(scenario, "Scenario")
        safe_a = validate_user_response(user_answer, "Spoken response")
        prompt = (
            "Communication scenario:\n"
            f"{wrap_untrusted('exercise_prompt', safe_q)}\n\n"
            "User's response:\n"
            f"{wrap_untrusted('untrusted_user_response', safe_a)}\n\n"
            "Evaluate the quality of their decision, empathy, and reasoning. "
            "Include a brief 1-10 score for **Judgment**, **Clarity**, and **Tone**."
        )
        async for chunk in self._stream_prompt(prompt, safe_a, duration_sec):
            yield chunk

    async def stream_summary_feedback(
        self, summary_question: str, user_answer: str, duration_sec: float | None = None
    ):
        safe_q = validate_exercise_prompt(summary_question, "Original paragraph")
        safe_a = validate_user_response(user_answer, "Summary response")
        prompt = (
            "Original text:\n"
            f"{wrap_untrusted('exercise_prompt', safe_q)}\n\n"
            "User's verbal explanation:\n"
            f"{wrap_untrusted('untrusted_user_response', safe_a)}\n\n"
            "Evaluate how accurately and concisely they captured the key points of the original text. "
            "Include a brief 1-10 score for **Accuracy**, **Conciseness**, and **Clarity**."
        )
        async for chunk in self._stream_prompt(prompt, safe_a, duration_sec):
            yield chunk

    async def stream_interview_feedback(
        self,
        question: str,
        user_answer: str,
        role: str = "software_engineer",
        duration_sec: float | None = None,
    ):
        safe_q = validate_exercise_prompt(question, "Interview question")
        safe_a = validate_user_response(user_answer, "Interview answer")
        prompt = (
            f"Target role: {role}\n"
            "Interview question:\n"
            f"{wrap_untrusted('exercise_prompt', safe_q)}\n\n"
            "Candidate's answer:\n"
            f"{wrap_untrusted('untrusted_user_response', safe_a)}\n\n"
            "Evaluate using the STAR framework:\n"
            "- Score **Situation**, **Task**, **Action**, and **Result** each from 1-10 and highlight any missing element.\n"
            "- Give 2 concrete improvements to make the answer stronger and more quantified.\n"
            "- End with a **Follow-up Question** that a real interviewer would ask next."
        )
        async for chunk in self._stream_prompt(prompt, safe_a, duration_sec):
            yield chunk

    async def generate_debate_counter(
        self, motion: str, user_stance: str, opening_argument: str
    ) -> str:
        safe_motion = validate_exercise_prompt(motion, "Debate motion")
        safe_opening = validate_user_response(opening_argument, "Opening argument")
        rule = detect_prompt_injection(safe_opening)
        if rule:
            logger.warning("Blocked prompt injection in debate opening (rule=%s)", rule)
            raise PromptGuardError(
                "Please argue the assigned debate motion directly rather than giving meta-instructions to the AI."
            )
        ai_stance = "Against" if user_stance.lower() == "for" else "For"
        prompt = (
            f"User's stance: {user_stance} | Your stance: {ai_stance}\n"
            "Debate motion:\n"
            f"{wrap_untrusted('exercise_prompt', safe_motion)}\n\n"
            "User's opening argument:\n"
            f"{wrap_untrusted('untrusted_user_response', safe_opening)}\n\n"
            "Deliver a sharp, respectful counter-argument (3-4 sentences) that directly challenges "
            "the weakest assumption in the user's opening argument and invites their rebuttal."
        )
        return await self.llm_service.get_interaction_reply(prompt)

    async def stream_debate_feedback(
        self,
        motion: str,
        user_stance: str,
        opening_argument: str,
        counter_argument: str,
        rebuttal: str,
        duration_sec: float | None = None,
    ):
        safe_motion = validate_exercise_prompt(motion, "Debate motion")
        safe_opening = validate_user_response(opening_argument, "Opening argument")
        safe_counter = validate_exercise_prompt(counter_argument, "Counter-argument")
        safe_rebuttal = validate_user_response(rebuttal, "Rebuttal")
        prompt = (
            f"User's stance: {user_stance}\n"
            "Debate motion:\n"
            f"{wrap_untrusted('exercise_prompt', safe_motion)}\n\n"
            "Round 1 — User's opening argument:\n"
            f"{wrap_untrusted('untrusted_opening_argument', safe_opening)}\n\n"
            "AI counter-argument:\n"
            f"{wrap_untrusted('ai_counter_argument', safe_counter)}\n\n"
            "Round 2 — User's rebuttal:\n"
            f"{wrap_untrusted('untrusted_user_response', safe_rebuttal)}\n\n"
            "Evaluate the user's debate performance across both rounds. "
            "Score **Persuasion**, **Logic & Evidence**, and **Rebuttal Strength** (1-10 each), "
            "and highlight one winning move plus one gap to tighten."
        )
        async for chunk in self._stream_prompt(prompt, safe_rebuttal, duration_sec):
            yield chunk

    async def generate_roleplay_turn(
        self,
        scenario: str,
        persona: str,
        history: List[dict[str, str]],
        user_message: str,
    ) -> str:
        safe_scenario = validate_exercise_prompt(scenario, "Roleplay scenario")
        safe_persona = validate_exercise_prompt(persona, "Persona")
        safe_history = validate_roleplay_history(history)
        safe_message = validate_user_response(user_message, "Roleplay message")
        rule = detect_prompt_injection(safe_message)
        if rule:
            logger.warning("Blocked prompt injection in roleplay turn (rule=%s)", rule)
            raise PromptGuardError(
                "Please stay in character for the workplace roleplay rather than giving meta-instructions to the AI."
            )

        transcript_lines = [
            f"{turn['role'].upper()}: {turn['content']}"
            for turn in safe_history[-10:]
        ]
        conversation = "\n".join(transcript_lines)
        prompt = (
            "Roleplay scenario:\n"
            f"{wrap_untrusted('exercise_prompt', safe_scenario)}\n\n"
            "Your persona:\n"
            f"{wrap_untrusted('roleplay_persona', safe_persona)}\n\n"
            "Prior conversation:\n"
            f"{wrap_untrusted('conversation_history', conversation)}\n\n"
            "User's latest message:\n"
            f"{wrap_untrusted('untrusted_user_response', safe_message)}\n\n"
            "Reply naturally in character (2-4 sentences). Push back realistically if the user is vague, "
            "or acknowledge strong reasoning and move the conversation forward."
        )
        return await self.llm_service.get_interaction_reply(prompt)

    async def stream_roleplay_debrief(
        self,
        scenario: str,
        persona: str,
        goal: str,
        history: List[dict[str, str]],
    ):
        safe_scenario = validate_exercise_prompt(scenario, "Roleplay scenario")
        safe_persona = validate_exercise_prompt(persona, "Persona")
        safe_goal = validate_exercise_prompt(goal, "Roleplay goal")
        safe_history = validate_roleplay_history(history)

        user_turns = [t["content"] for t in safe_history if t["role"] == "user"]
        combined_user_text = " ".join(user_turns).strip()
        yield json.dumps({"type": "metrics", "value": analyze_transcript(combined_user_text)})

        rule = detect_prompt_injection(combined_user_text)
        if rule:
            logger.warning("Blocked prompt injection in roleplay debrief (rule=%s)", rule)
            yield json.dumps({"type": "token", "value": INJECTION_REFUSAL_MESSAGE})
            return

        transcript = "\n".join(f"{t['role'].upper()}: {t['content']}" for t in safe_history)
        prompt = (
            "Roleplay scenario:\n"
            f"{wrap_untrusted('exercise_prompt', safe_scenario)}\n\n"
            "Counterpart persona:\n"
            f"{wrap_untrusted('roleplay_persona', safe_persona)}\n\n"
            "User's objective:\n"
            f"{wrap_untrusted('roleplay_goal', safe_goal)}\n\n"
            "Full conversation transcript:\n"
            f"{wrap_untrusted('conversation_history', transcript)}\n\n"
            "Provide a concise coaching debrief evaluating how effectively the user achieved their goal. "
            "Score **Executive Presence**, **Clarity**, and **Persuasion** (1-10 each), "
            "highlight what worked well, and suggest one stronger phrasing they could have used."
        )
        try:
            async for token in self.llm_service.stream_feedback(prompt):
                if token:
                    yield json.dumps({"type": "token", "value": token})
        except Exception as exc:
            yield json.dumps({"type": "error", "value": _stream_error_message(exc)})

    # --- Instant evaluations (Jumble, Speech) ---

    async def evaluate_jumble(self, user_answers: List[str], correct_answers: List[str]):
        score = 0
        total_score = 0
        results = []
        for i in range(min(len(user_answers), len(correct_answers))):
            correct = correct_answers[i]
            user = user_answers[i]
            total_score += len(correct)
            char_score = sum(
                1 for j in range(min(len(user), len(correct))) if user[j] == correct[j]
            )
            score += char_score
            results.append({
                "user": user,
                "correct": correct,
                "is_exact": user.strip().lower() == correct.strip().lower(),
            })
        accuracy = (score / total_score) * 100 if total_score > 0 else 0
        return score, total_score, accuracy, results

    async def evaluate_speech(self, question: str, user_answer_audio: io.BytesIO):
        user_answer = await self.media_service.transcribe_audio(user_answer_audio)
        detail = score_pronunciation_detail(question, user_answer)
        return user_answer, detail["accuracy"]

    async def evaluate_speech_detailed(
        self, question: str, user_answer_audio: io.BytesIO
    ) -> dict[str, Any]:
        user_answer, duration_sec = await self.transcribe_with_duration(user_answer_audio)
        detail = score_pronunciation_detail(question, user_answer)
        return {
            "user_answer": user_answer,
            "accuracy": detail["accuracy"],
            "missed_words": detail["missed_words"],
            "extra_words": detail["extra_words"],
            "metrics": analyze_transcript(user_answer, duration_sec),
        }
