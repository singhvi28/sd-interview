from dataclasses import dataclass
from typing import Any, AsyncIterator, Dict, Optional, Protocol, runtime_checkable


@dataclass
class LLMChunk:
    delta: str
    is_final: bool = False
    full_text: Optional[str] = None


@runtime_checkable
class LLMProvider(Protocol):
    """Protocol for streaming LLM inference providers."""

    async def start(self) -> None:
        """Initialize provider resources or handshake."""
        ...

    async def send_turn(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        image_bytes: Optional[bytes] = None,
        image_mime_type: str = "image/png"
    ) -> AsyncIterator[Dict[str, Any]]:
        """
        Yields chunk dictionaries:
        - {"type": "delta", "text": str}
        - {"type": "result", "response": str}
        """
        ...

    async def terminate(self) -> None:
        """Release provider connections or processes."""
        ...
