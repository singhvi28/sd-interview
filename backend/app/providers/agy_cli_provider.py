from typing import Any, AsyncIterator, Dict, Optional
from .base import LLMProvider
from ..agy_manager import AgySession
from ..config import DEFAULT_MODEL


class AgyCliProvider(LLMProvider):
    """
    Decoupled adapter wrapping the local agy CLI subprocess under the LLMProvider protocol.
    Acts as zero-config local fallback when no direct GEMINI_API_KEY is supplied.
    """

    def __init__(self, model: str = DEFAULT_MODEL, effort: str = "medium"):
        self.session = AgySession(model=model, effort=effort)

    async def start(self) -> None:
        await self.session.start()

    async def send_turn(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        image_bytes: Optional[bytes] = None,
        image_mime_type: str = "image/png"
    ) -> AsyncIterator[Dict[str, Any]]:
        full_prompt = prompt
        if system_prompt:
            full_prompt = f"[SYSTEM INSTRUCTIONS]\n{system_prompt}\n\n{prompt}"
        async for chunk in self.session.send_turn(full_prompt):
            yield chunk

    async def terminate(self) -> None:
        await self.session.terminate()
