import io
import json
from typing import Any, List

from fastapi import Depends

from src.services.v2.analytics_service import analyze_transcript, score_pronunciation_detail
from src.services.v2.llm_service import LLMService, is_invalid_key_error
from src.services.v2.media_service import MediaService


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
        prompt = (
            f"The user was asked to speak on this topic for one minute:\n{question}\n\n"
            f"The user's talk:\n{user_answer}\n\n"
            "Evaluate how well they covered the topic without hesitation or deviation. "
            "Include a brief 1-10 score for **Clarity**, **Structure**, and **Delivery**."
        )
        async for chunk in self._stream_prompt(prompt, user_answer, duration_sec):
            yield chunk

    async def stream_scenario_feedback(
        self, scenario: str, user_answer: str, duration_sec: float | None = None
    ):
        prompt = (
            f"Scenario:\n{scenario}\n\n"
            f"The user's response:\n{user_answer}\n\n"
            "Evaluate the quality of their decision, empathy, and reasoning. "
            "Include a brief 1-10 score for **Judgment**, **Clarity**, and **Tone**."
        )
        async for chunk in self._stream_prompt(prompt, user_answer, duration_sec):
            yield chunk

    async def stream_summary_feedback(
        self, summary_question: str, user_answer: str, duration_sec: float | None = None
    ):
        prompt = (
            f"Original text:\n{summary_question}\n\n"
            f"User's verbal explanation:\n{user_answer}\n\n"
            "Evaluate how accurately and concisely they captured the key points of the original text. "
            "Include a brief 1-10 score for **Accuracy**, **Conciseness**, and **Clarity**."
        )
        async for chunk in self._stream_prompt(prompt, user_answer, duration_sec):
            yield chunk

    async def stream_interview_feedback(
        self,
        question: str,
        user_answer: str,
        role: str = "software_engineer",
        duration_sec: float | None = None,
    ):
        prompt = (
            f"Target role: {role}\n"
            f"Interview question:\n{question}\n\n"
            f"Candidate's answer:\n{user_answer}\n\n"
            "Evaluate using the STAR framework:\n"
            "- Score **Situation**, **Task**, **Action**, and **Result** each from 1-10 and highlight any missing element.\n"
            "- Give 2 concrete improvements to make the answer stronger and more quantified.\n"
            "- End with a **Follow-up Question** that a real interviewer would ask next."
        )
        async for chunk in self._stream_prompt(prompt, user_answer, duration_sec):
            yield chunk

    async def generate_debate_counter(
        self, motion: str, user_stance: str, opening_argument: str
    ) -> str:
        ai_stance = "Against" if user_stance.lower() == "for" else "For"
        prompt = (
            f"Debate motion: {motion}\n"
            f"User's stance: {user_stance}\n"
            f"Your stance: {ai_stance}\n\n"
            f"User's opening argument:\n{opening_argument}\n\n"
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
        prompt = (
            f"Debate motion: {motion}\n"
            f"User's stance: {user_stance}\n\n"
            f"Round 1 — User's opening argument:\n{opening_argument}\n\n"
            f"AI counter-argument:\n{counter_argument}\n\n"
            f"Round 2 — User's rebuttal:\n{rebuttal}\n\n"
            "Evaluate the user's debate performance across both rounds. "
            "Score **Persuasion**, **Logic & Evidence**, and **Rebuttal Strength** (1-10 each), "
            "and highlight one winning move plus one gap to tighten."
        )
        async for chunk in self._stream_prompt(prompt, rebuttal, duration_sec):
            yield chunk

    async def generate_roleplay_turn(
        self,
        scenario: str,
        persona: str,
        history: List[dict[str, str]],
        user_message: str,
    ) -> str:
        transcript_lines = [
            f"{turn.get('role', 'user').upper()}: {turn.get('content', '')}"
            for turn in history[-10:]
        ]
        transcript_lines.append(f"USER: {user_message}")
        conversation = "\n".join(transcript_lines)
        prompt = (
            f"Roleplay scenario: {scenario}\n"
            f"Your persona: {persona}\n\n"
            f"Conversation so far:\n{conversation}\n\n"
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
        user_turns = [t.get("content", "") for t in history if t.get("role") == "user"]
        combined_user_text = " ".join(user_turns).strip()
        yield json.dumps({"type": "metrics", "value": analyze_transcript(combined_user_text)})

        transcript = "\n".join(
            f"{turn.get('role', 'user').upper()}: {turn.get('content', '')}"
            for turn in history
        )
        prompt = (
            f"Roleplay scenario: {scenario}\n"
            f"Counterpart persona: {persona}\n"
            f"User's objective: {goal}\n\n"
            f"Full conversation transcript:\n{transcript}\n\n"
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
