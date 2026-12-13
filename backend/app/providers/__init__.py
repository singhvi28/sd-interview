import os
from typing import Optional
from .base import LLMProvider
from .fake_provider import FakeProvider
from .gemini_provider import GeminiProvider
from .context_manager import RollingContextManager
from ..config import GEMINI_MODEL


def get_provider(
    provider_name: Optional[str] = None,
    model: Optional[str] = None
) -> LLMProvider:
    """
    Factory creating an LLMProvider instance based on environment or explicit parameter:
    1. 'fake' or env USE_FAKE_LLM=1 -> FakeProvider
    2. default -> GeminiProvider
    """
    selected = (provider_name or os.getenv("LLM_PROVIDER", "")).lower()

    if selected == "fake" or os.getenv("USE_FAKE_LLM") in ("1", "true"):
        return FakeProvider()

    gemini_key = os.getenv("GEMINI_API_KEY")
    return GeminiProvider(api_key=gemini_key, model=model or GEMINI_MODEL)


__all__ = [
    "LLMProvider",
    "FakeProvider",
    "GeminiProvider",
    "RollingContextManager",
    "get_provider"
]
