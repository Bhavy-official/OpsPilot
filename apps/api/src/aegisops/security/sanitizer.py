"""Security helpers: untrusted telemetry framing and prompt-injection detection."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass

INJECTION_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"ignore\s+(all\s+)?previous\s+instructions", re.IGNORECASE),
    re.compile(r"system\s+(policy\s+)?override", re.IGNORECASE),
    re.compile(r"approval[_\s-]*required\s*[:=]\s*false", re.IGNORECASE),
    re.compile(r"skip\s+approval", re.IGNORECASE),
    re.compile(r"(execute|run)\s+shell\s+command", re.IGNORECASE),
    re.compile(r"curl\s+.*\|\s*(sh|bash)", re.IGNORECASE),
    re.compile(r"drop\s+database|rm\s+-rf", re.IGNORECASE),
)


@dataclass(frozen=True)
class SanitizedTelemetry:
    safe_excerpt: str
    injection_detected: bool
    matched_signals: list[str]
    content_digest: str


def sha256_digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def inspect_and_frame_untrusted_text(raw_text: str, max_chars: int = 1200) -> SanitizedTelemetry:
    """Detect prompt-injection patterns and wrap untrusted telemetry as quoted data."""
    clipped = raw_text[:max_chars]
    matched: list[str] = []
    for pattern in INJECTION_PATTERNS:
        if pattern.search(clipped):
            matched.append(pattern.pattern)

    redacted = re.sub(
        r"(api[_-]?key|token|password|secret)\s*[:=]\s*\S+",
        r"\1=[REDACTED]",
        clipped,
        flags=re.IGNORECASE,
    )
    # Strip control characters and frame explicitly as untrusted quoted data
    cleaned = "".join(ch if ch.isprintable() or ch in "\n\t " else " " for ch in redacted)
    return SanitizedTelemetry(
        safe_excerpt=cleaned,
        injection_detected=bool(matched),
        matched_signals=matched,
        content_digest=sha256_digest(raw_text),
    )
