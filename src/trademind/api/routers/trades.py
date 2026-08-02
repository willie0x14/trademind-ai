from __future__ import annotations

import uuid

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import select

from trademind.api.deps import CurrentUser, DbSession, EmbeddingProviderDep
from trademind.models.entities import Trade
from trademind.schemas.trades import TradeCreate, TradeRead
from trademind.services.trades import create_trade_with_embedding

router = APIRouter(prefix="/trades", tags=["trades"])


@router.post("", response_model=TradeRead, status_code=status.HTTP_201_CREATED)
async def create_trade(
    payload: TradeCreate,
    db: DbSession,
    provider: EmbeddingProviderDep,
    current_user: CurrentUser,
) -> Trade:
    return await create_trade_with_embedding(
        db,
        user_id=current_user.id,
        payload=payload,
        provider=provider,
    )


@router.get("", response_model=list[TradeRead])
async def list_trades(
    db: DbSession,
    current_user: CurrentUser,
    limit: int = Query(default=50, ge=1, le=200),
) -> list[Trade]:
    stmt = (
        select(Trade)
        .where(Trade.user_id == current_user.id)
        .order_by(Trade.entry_time.desc().nullslast(), Trade.created_at.desc())
        .limit(limit)
    )
    return list((await db.scalars(stmt)).all())


@router.get("/{trade_id}", response_model=TradeRead)
async def get_trade(
    trade_id: uuid.UUID,
    db: DbSession,
    current_user: CurrentUser,
) -> Trade:
    trade = await db.scalar(
        select(Trade).where(Trade.id == trade_id, Trade.user_id == current_user.id)
    )
    if trade is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Trade not found.")
    return trade
