import asyncio
from typing import Any, AsyncIterator, Dict, List, Optional
from .base import LLMProvider


class FakeProvider(LLMProvider):
    """
    Fast, deterministic LLM provider for tests.
    Emits configurable canned responses in sub-millisecond deltas.
    """

    def __init__(
        self,
        responses: Optional[List[str]] = None,
        default_response: str = "PONG_TEST",
        chunk_size: int = 15,
        delay_seconds: float = 0.001
    ):
        self.responses = list(responses) if responses else []
        self.default_response = default_response
        self.chunk_size = chunk_size
        self.delay_seconds = delay_seconds
        self.turn_count = 0
        self.is_started = False

    async def start(self) -> None:
        self.is_started = True

    async def send_turn(
        self,
        prompt: str,
        system_prompt: Optional[str] = None
    ) -> AsyncIterator[Dict[str, Any]]:
        self.turn_count += 1
        if self.responses:
            full_text = self.responses.pop(0)
        else:
            full_text = self.default_response

        # Break text into chunks
        for i in range(0, len(full_text), self.chunk_size):
            chunk = full_text[i : i + self.chunk_size]
            if self.delay_seconds > 0:
                await asyncio.sleep(self.delay_seconds)
            yield {"type": "delta", "text": chunk}

        yield {"type": "result", "response": full_text}

    async def terminate(self) -> None:
        self.is_started = False
