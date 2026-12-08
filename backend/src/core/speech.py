import io

from gtts import gTTS
from pydub import AudioSegment, effects
import speech_recognition as sr

from src.core.errors import AudioValidationError, UpstreamServiceError

ACCENT_TLD_MAP = {
    "us": "com",
    "uk": "co.uk",
    "in": "co.in",
    "au": "com.au",
}


class SpeechService:
    def __init__(self):
        self.recognizer = sr.Recognizer()

    async def speech_to_text_with_duration(self, audio_file: io.BytesIO) -> tuple[str, float]:
        try:
            audio_segment = AudioSegment.from_file(audio_file)
            duration_sec = round(len(audio_segment) / 1000.0, 2)
            audio_segment = effects.normalize(audio_segment)
            audio_segment = audio_segment.set_channels(1)
            wav_io = io.BytesIO()
            audio_segment.export(wav_io, format="wav")
            wav_io.seek(0)

            with sr.AudioFile(wav_io) as source:
                self.recognizer.adjust_for_ambient_noise(source, duration=0.5)
                audio_data = self.recognizer.record(source)

            text = self.recognizer.recognize_google(audio_data)
            return text, duration_sec
        except sr.UnknownValueError:
            raise AudioValidationError(
                "Could not understand your audio. Please speak clearly and try again."
            )
        except sr.RequestError as e:
            raise UpstreamServiceError(f"Speech recognition service unavailable: {e}")
        except Exception as e:
            raise AudioValidationError(f"Failed to process audio: {str(e)}", status_code=500)

    async def speech_to_text(self, audio_file: io.BytesIO) -> str:
        text, _ = await self.speech_to_text_with_duration(audio_file)
        return text

    async def text_to_speech(self, text: str, accent: str = "us") -> io.BytesIO:
        tld = ACCENT_TLD_MAP.get((accent or "us").lower(), "com")
        try:
            tts = gTTS(text=text, lang="en", tld=tld)
            audio_fp = io.BytesIO()
            tts.write_to_fp(audio_fp)
            audio_fp.seek(0)
            return audio_fp
        except Exception as e:
            raise UpstreamServiceError(f"Text-to-speech service unavailable: {e}")
