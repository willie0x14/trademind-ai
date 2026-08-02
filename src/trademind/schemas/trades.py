from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from trademind.models.enums import TradeDirection, TradeOutcome


class TradeCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    asset: str = Field(min_length=1, max_length=50)
    direction: TradeDirection
    timeframe: str | None = Field(default=None, max_length=30)
    strategy: str | None = Field(default=None, max_length=120)
    setup_tags: list[str] = Field(default_factory=list)
    mistake_tags: list[str] = Field(default_factory=list)
    entry_time: datetime | None = None
    exit_time: datetime | None = None
    entry_price: Decimal | None = None
    stop_loss: Decimal | None = None
    take_profit: Decimal | None = None
    quantity: Decimal | None = None
    result_r: float | None = None
    pnl_amount: Decimal | None = None
    outcome: TradeOutcome
    thesis: str | None = None
    review: str | None = None
    market_context: dict[str, Any] = Field(default_factory=dict)

    @field_validator("asset")
    @classmethod
    def normalize_asset(cls, value: str) -> str:
        return value.strip().upper()


class TradeRead(TradeCreate):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    journal_record_id: uuid.UUID | None = None
    created_at: datetime
    updated_at: datetime
