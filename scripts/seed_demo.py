from __future__ import annotations

import asyncio
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from trademind.db.session import get_session_factory
from trademind.models.entities import User
from trademind.models.enums import TradeDirection, TradeOutcome
from trademind.schemas.trades import TradeCreate
from trademind.services.embeddings import HashEmbeddingProvider
from trademind.services.trades import create_trade_with_embedding

DEMO_EMAIL = "demo@trademind.local"
DEMO_USER_ID = uuid.UUID("b427e950-4e62-4f50-ab13-6823349c34d1")


async def main() -> None:
    provider = HashEmbeddingProvider()
    async with get_session_factory()() as db:
        user = await db.scalar(select(User).where(User.email == DEMO_EMAIL))
        if user is None:
            user = User(id=DEMO_USER_ID, email=DEMO_EMAIL, display_name="Demo Trader")
            db.add(user)
            await db.commit()
            await db.refresh(user)

        examples = [
            (TradeOutcome.WIN, 2.2, ["liquidity_sweep", "mss", "fvg"], []),
            (TradeOutcome.LOSS, -1.0, ["fvg"], ["early_entry", "no_displacement"]),
            (TradeOutcome.WIN, 1.6, ["liquidity_sweep", "displacement", "fvg"], []),
            (TradeOutcome.LOSS, -1.0, ["fvg"], ["against_htf_bias"]),
            (TradeOutcome.BREAKEVEN, 0.0, ["liquidity_sweep", "fvg"], ["moved_stop"]),
            (TradeOutcome.WIN, 2.8, ["liquidity_sweep", "mss", "order_block"], []),
            (TradeOutcome.LOSS, -1.0, ["order_block"], ["fomo", "early_entry"]),
            (TradeOutcome.WIN, 1.3, ["liquidity_sweep", "fvg"], []),
        ]
        now = datetime.now(UTC)
        for index, (outcome, result_r, setup_tags, mistake_tags) in enumerate(examples):
            payload = TradeCreate(
                asset="BTCUSDT",
                direction=TradeDirection.LONG,
                timeframe="15m",
                strategy="ICT",
                setup_tags=setup_tags,
                mistake_tags=mistake_tags,
                entry_time=now - timedelta(days=index + 1),
                result_r=result_r,
                outcome=outcome,
                thesis="4H bullish bias; wait for sell-side liquidity sweep and displacement.",
                review=(
                    "Followed plan."
                    if outcome == TradeOutcome.WIN
                    else "Review execution error."
                ),
                market_context={"htf_bias": "bullish"},
            )
            await create_trade_with_embedding(
                db,
                user_id=user.id,
                payload=payload,
                provider=provider,
            )

        print(f"Demo user id: {user.id}")
        print("Seeded 8 trades. Use this id as the X-User-Id header for API requests.")


if __name__ == "__main__":
    asyncio.run(main())
