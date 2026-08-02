from __future__ import annotations

import hashlib
import math
import re
from dataclasses import dataclass
from typing import Protocol

TOKEN_PATTERN = re.compile(r"[A-Za-z0-9_\-]+|[\u4e00-\u9fff]")


class EmbeddingProvider(Protocol):
    @property
    def name(self) -> str: ...

    @property
    def model(self) -> str: ...

    @property
    def dimensions(self) -> int: ...

    async def embed(self, text: str) -> list[float]: ...


@dataclass(frozen=True)
class HashEmbeddingProvider:
    """Dependency-free development embedding.

    This is deterministic feature hashing, not a semantic production embedding model.
    It keeps local development and tests runnable without an external API key.
    """

    dimensions: int = 1536
    name: str = "local"
    model: str = "feature-hash-v1"

    async def embed(self, text: str) -> list[float]:
        vector = [0.0] * self.dimensions
        tokens = TOKEN_PATTERN.findall(text.lower())
        for token in tokens:
            digest = hashlib.blake2b(token.encode("utf-8"), digest_size=16).digest()
            index = int.from_bytes(digest[:8], "big") % self.dimensions
            sign = 1.0 if digest[8] & 1 else -1.0
            vector[index] += sign

        norm = math.sqrt(sum(value * value for value in vector))
        if norm == 0:
            return vector
        return [value / norm for value in vector]


def build_trade_embedding_text(
    *,
    asset: str,
    direction: str,
    timeframe: str | None,
    strategy: str | None,
    setup_tags: list[str],
    mistake_tags: list[str],
    thesis: str | None,
    review: str | None,
    market_context: dict[str, object],
) -> str:
    parts = [
        f"Asset: {asset}",
        f"Direction: {direction}",
        f"Timeframe: {timeframe or 'unknown'}",
        f"Strategy: {strategy or 'unknown'}",
        f"Setup tags: {', '.join(setup_tags) or 'none'}",
        f"Mistake tags: {', '.join(mistake_tags) or 'none'}",
        f"Thesis: {thesis or ''}",
        f"Review: {review or ''}",
        f"Market context: {market_context}",
    ]
    return "\n".join(parts)


def build_candidate_embedding_text(
    *,
    asset: str,
    direction: str,
    timeframe: str | None,
    strategy: str | None,
    setup_tags: list[str],
    thesis: str,
    observed_signals: dict[str, object],
) -> str:
    return "\n".join(
        [
            f"Asset: {asset}",
            f"Direction: {direction}",
            f"Timeframe: {timeframe or 'unknown'}",
            f"Strategy: {strategy or 'unknown'}",
            f"Setup tags: {', '.join(setup_tags) or 'none'}",
            f"Thesis: {thesis}",
            f"Observed signals: {observed_signals}",
        ]
    )
