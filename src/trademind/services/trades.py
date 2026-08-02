from __future__ import annotations

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from trademind.models.entities import Trade, TradeEmbedding
from trademind.schemas.trades import TradeCreate
from trademind.services.embeddings import EmbeddingProvider, build_trade_embedding_text


async def create_trade_with_embedding(
    db: AsyncSession,
    *,
    user_id: uuid.UUID,
    payload: TradeCreate,
    provider: EmbeddingProvider,
) -> Trade:
    trade = await add_trade_with_embedding(
        db,
        user_id=user_id,
        payload=payload,
        provider=provider,
    )
    await db.commit()
    await db.refresh(trade)
    return trade


async def add_trade_with_embedding(
    db: AsyncSession,
    *,
    user_id: uuid.UUID,
    payload: TradeCreate,
    provider: EmbeddingProvider,
    journal_record_id: uuid.UUID | None = None,
) -> Trade:
    trade = Trade(user_id=user_id, journal_record_id=journal_record_id, **payload.model_dump())
    db.add(trade)
    await db.flush()

    content = build_trade_embedding_text(
        asset=trade.asset,
        direction=trade.direction.value,
        timeframe=trade.timeframe,
        strategy=trade.strategy,
        setup_tags=trade.setup_tags,
        mistake_tags=trade.mistake_tags,
        thesis=trade.thesis,
        review=trade.review,
        market_context=trade.market_context,
    )
    vector = await provider.embed(content)
    db.add(
        TradeEmbedding(
            trade_id=trade.id,
            user_id=trade.user_id,
            content=content,
            embedding=vector,
            provider=provider.name,
            model=provider.model,
        )
    )
    await db.flush()
    return trade
