"""Provider-neutral LLM adapter with deterministic demo mode."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from aegisops.config import get_settings


@dataclass(frozen=True)
class ModelCallResult:
    provider: str
    model: str
    content: dict[str, Any]
    token_usage: int
    simulated_deterministic: bool


class ModelAdapter:
    """Provider-neutral interface; deterministic mock runs without external API keys."""

    def __init__(self) -> None:
        settings = get_settings()
        self.provider = settings.llm_provider
        self.model = settings.llm_model or "mock-deterministic-v1"
        self.api_key = settings.llm_api_key

    @property
    def is_deterministic_demo(self) -> bool:
        return self.provider == "mock" or not self.api_key

    def describe(self) -> dict[str, object]:
        return {
            "provider": "mock" if self.is_deterministic_demo else self.provider,
            "model": self.model,
            "deterministic_demo": self.is_deterministic_demo,
            "fallback_provider": get_settings().llm_fallback_provider or None,
        }
