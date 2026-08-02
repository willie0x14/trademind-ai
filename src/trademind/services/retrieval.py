from __future__ import annotations

import uuid
from dataclasses import dataclass

from sqlalchemy import Select, select
from sqlalchemy.ext.asyncio import AsyncSession

from trademind.models.entities import Trade, TradeEmbedding
from trademind.models.enums import TradeDirection, TradeOutcome


@dataclass(frozen=True)
class RetrievedTrade:
    trade_id: uuid.UUID
    asset: str
    direction: TradeDirection
    outcome: TradeOutcome
    result_r: float | None
    similarity: float
    setup_tags: list[str]
    mistake_tags: list[str]


async def retrieve_similar_trades(
    db: AsyncSession,
    *,
    user_id: uuid.UUID,
    query_embedding: list[float],
    direction: TradeDirection,
    top_k: int,
    min_similarity: float,
) -> list[RetrievedTrade]:
    distance = TradeEmbedding.embedding.cosine_distance(query_embedding).label("distance")
    stmt: Select[tuple[Trade, float]] = (
        select(Trade, distance)
        .join(TradeEmbedding, TradeEmbedding.trade_id == Trade.id)
        .where(
            Trade.user_id == user_id,
            Trade.direction == direction,
            Trade.outcome != TradeOutcome.OPEN,
        )
        .order_by(distance.asc())
        .limit(top_k)
    )
    rows = (await db.execute(stmt)).all()

    results: list[RetrievedTrade] = []
    for trade, raw_distance in rows:
        similarity = 1.0 - float(raw_distance)
        if similarity < min_similarity:
            continue
        results.append(
            RetrievedTrade(
                trade_id=trade.id,
                asset=trade.asset,
                direction=trade.direction,
                outcome=trade.outcome,
                result_r=trade.result_r,
                similarity=similarity,
                setup_tags=trade.setup_tags,
                mistake_tags=trade.mistake_tags,
            )
        )
    return results
