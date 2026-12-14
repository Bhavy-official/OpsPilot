"""Configurable embedding provider with deterministic offline mock adapter."""

from __future__ import annotations

import hashlib
import math
import re
from typing import Protocol


class EmbeddingProvider(Protocol):
    @property
    def provider_name(self) -> str: ...

    @property
    def available(self) -> bool: ...

    def embed_text(self, text: str) -> list[float] | None: ...


class DeterministicHashEmbedder:
    """Deterministic feature-hashing embedder for offline demo & reproducible tests."""

    def __init__(self, dimensions: int = 384) -> None:
        self._dimensions = dimensions

    @property
    def provider_name(self) -> str:
        return "mock-hash-384"

    @property
    def available(self) -> bool:
        return True

    def embed_text(self, text: str) -> list[float]:
        vec = [0.0] * self._dimensions
        tokens = re.findall(r"[a-z0-9_]+", text.lower())
        if not tokens:
            return vec
        for token in tokens:
            digest = hashlib.sha256(token.encode("utf-8")).digest()
            idx = int.from_bytes(digest[:4], "big") % self._dimensions
            sign = 1.0 if (digest[4] & 1) == 0 else -1.0
            vec[idx] += sign
        norm = math.sqrt(sum(v * v for v in vec))
        if norm > 0:
            vec = [v / norm for v in vec]
        return vec


class DisabledEmbedder:
    """Used when embeddings are unavailable to trigger explicit keyword-only degraded mode."""

    @property
    def provider_name(self) -> str:
        return "disabled"

    @property
    def available(self) -> bool:
        return False

    def embed_text(self, text: str) -> list[float] | None:
        return None


def cosine_similarity(a: list[float], b: list[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (norm_a * norm_b)
