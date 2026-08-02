import math

import pytest

from trademind.services.embeddings import HashEmbeddingProvider


@pytest.mark.asyncio
async def test_hash_embedding_is_deterministic_and_normalized() -> None:
    provider = HashEmbeddingProvider(dimensions=128)

    first = await provider.embed("BTC long FVG liquidity sweep")
    second = await provider.embed("BTC long FVG liquidity sweep")

    assert first == second
    assert len(first) == 128
    assert math.isclose(math.sqrt(sum(value * value for value in first)), 1.0)
