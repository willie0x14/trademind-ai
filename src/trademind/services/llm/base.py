from __future__ import annotations

from typing import Any, Protocol


class StructuredLLM(Protocol):
    """Port for extraction and explanation providers.

    The domain layer must never depend directly on a vendor SDK. Implementations
    should return validated structured data and preserve source evidence.
    """

    provider_name: str
    model_name: str

    async def extract_trade(self, text: str) -> dict[str, Any]: ...

    async def explain_candidate(self, context: dict[str, Any]) -> dict[str, Any]: ...
