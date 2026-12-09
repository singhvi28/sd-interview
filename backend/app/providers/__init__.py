import os
from typing import Optional
from .base import LLMProvider, LLMChunk
from .fake_provider import FakeProvider
from .gemini_provider import GeminiProvider
from .agy_cli_provider import AgyCliProvider
from .context_manager import RollingContextManager
from ..config import DEFAULT_MODEL, GEMINI_MODEL


def get_provider(
    provider_name: Optional[str] = None,
    model: Optional[str] = None
) -> LLMProvider:
    """
    Factory creating an LLMProvider instance based on environment or explicit parameter:
    1. 'fake' or env USE_FAKE_LLM=1 -> FakeProvider
    2. 'gemini' or presence of GEMINI_API_KEY -> GeminiProvider
    3. fallback -> AgyCliProvider
    """
    selected = (provider_name or os.getenv("LLM_PROVIDER", "")).lower()

    if selected == "fake" or os.getenv("USE_FAKE_LLM") in ("1", "true"):
        return FakeProvider()

    gemini_key = os.getenv("GEMINI_API_KEY")
    if selected == "gemini" or (gemini_key and selected != "agy"):
        # SessionActor passes DEFAULT_MODEL (an agy alias by default); map it to GEMINI_MODEL unless overridden
        if model and (model != DEFAULT_MODEL or os.getenv("DEFAULT_MODEL")):
            gemini_model = model
        else:
            gemini_model = GEMINI_MODEL
        return GeminiProvider(api_key=gemini_key, model=gemini_model)

    return AgyCliProvider(model=model or DEFAULT_MODEL)


__all__ = [
    "LLMProvider",
    "LLMChunk",
    "FakeProvider",
    "GeminiProvider",
    "AgyCliProvider",
    "RollingContextManager",
    "get_provider"
]
