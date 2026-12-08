import io

from fastapi import Depends

from src.core.speech import SpeechService


class MediaService:
    def __init__(self, speech_service: SpeechService = Depends()):
        self.speech_service = speech_service

    async def transcribe_audio(self, audio_file: io.BytesIO) -> str:
        return await self.speech_service.speech_to_text(audio_file)

    async def transcribe_audio_with_duration(self, audio_file: io.BytesIO) -> tuple[str, float]:
        return await self.speech_service.speech_to_text_with_duration(audio_file)

    async def generate_audio(self, text: str, accent: str = "us") -> io.BytesIO:
        return await self.speech_service.text_to_speech(text, accent=accent)
