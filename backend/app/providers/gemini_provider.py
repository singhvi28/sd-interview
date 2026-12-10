import os
import logging
from typing import Any, AsyncIterator, Dict, Optional
from .base import LLMProvider

logger = logging.getLogger("gemini_provider")


class GeminiProvider(LLMProvider):
    """
    Direct Google GenAI SDK provider for streaming inference without child process overhead.
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: str = "gemini-3-flash-preview"
    ):
        self.api_key = api_key or os.getenv("GEMINI_API_KEY")
        self.model = model
        self.client = None

    async def start(self) -> None:
        if not self.api_key:
            raise ValueError(
                "GEMINI_API_KEY is required to initialize GeminiProvider. "
                "Provide it in the constructor or set the GEMINI_API_KEY environment variable."
            )
        try:
            from google import genai
            self.client = genai.Client(api_key=self.api_key)
            logger.info(f"GeminiProvider initialized with model {self.model}")
        except Exception as e:
            logger.error(f"Failed to initialize google.genai client: {e}")
            raise

    async def transcribe_audio(
        self,
        audio_bytes: bytes,
        mime_type: str = "audio/webm"
    ) -> str:
        """
        Verbatim speech-to-text using Gemini 3 Flash's native audio understanding.
        Preserves vocalized fillers (um, uh, like) so filler analytics remain accurate.
        """
        if not self.client:
            await self.start()

        from google.genai import types

        prompt = (
            "Transcribe the candidate's spoken audio verbatim in English. "
            "Preserve filler words (such as um, uh, like, basically, you know) accurately. "
            "Output ONLY the spoken transcript text with no commentary, labels, or timestamps. "
            "If the audio contains only silence or background noise with no speech, output an empty string."
        )
        response = await self.client.aio.models.generate_content(
            model=self.model,
            contents=[
                prompt,
                types.Part.from_bytes(data=audio_bytes, mime_type=mime_type),
            ],
        )
        return (response.text or "").strip()

    async def send_turn(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        image_bytes: Optional[bytes] = None,
        image_mime_type: str = "image/png"
    ) -> AsyncIterator[Dict[str, Any]]:
        if not self.client:
            await self.start()

        from google.genai import types

        config = types.GenerateContentConfig()
        if system_prompt:
            config.system_instruction = system_prompt

        contents: Any = prompt
        if image_bytes:
            contents = [
                prompt,
                types.Part.from_bytes(data=image_bytes, mime_type=image_mime_type),
            ]

        full_chunks = []
        try:
            stream = await self.client.aio.models.generate_content_stream(
                model=self.model,
                contents=contents,
                config=config
            )
            async for chunk in stream:
                text = chunk.text or ""
                if text:
                    full_chunks.append(text)
                    yield {"type": "delta", "text": text}

            full_resp = "".join(full_chunks)
            yield {"type": "result", "response": full_resp}
        except Exception as e:
            logger.error(f"Gemini streaming error: {e}", exc_info=True)
            raise

    async def terminate(self) -> None:
        self.client = None
