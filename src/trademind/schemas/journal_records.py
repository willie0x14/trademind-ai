from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from trademind.models.enums import JournalReviewStatus, TradeDirection, TradeOutcome
from trademind.schemas.trades import TradeRead


class TradeDraftOverrides(BaseModel):
    model_config = ConfigDict(extra="forbid")

    asset: str | None = Field(default=None, min_length=1, max_length=50)
    direction: TradeDirection | None = None
    timeframe: str | None = Field(default=None, max_length=30)
    strategy: str | None = Field(default=None, max_length=120)
    setup_tags: list[str] | None = None
    mistake_tags: list[str] | None = None
    entry_time: datetime | None = None
    exit_time: datetime | None = None
    entry_price: Decimal | None = None
    stop_loss: Decimal | None = None
    take_profit: Decimal | None = None
    quantity: Decimal | None = None
    result_r: float | None = None
    pnl_amount: Decimal | None = None
    outcome: TradeOutcome | None = None
    thesis: str | None = None
    review: str | None = None
    market_context: dict[str, Any] | None = None

    @field_validator("asset")
    @classmethod
    def normalize_asset(cls, value: str | None) -> str | None:
        return value.strip().upper() if value is not None else None


class NormalizedTradeDraft(BaseModel):
    source_journal_record_id: uuid.UUID
    asset: str | None = None
    direction: TradeDirection | None = None
    timeframe: str | None = None
    strategy: str | None = None
    setup_tags: list[str] = Field(default_factory=list)
    mistake_tags: list[str] = Field(default_factory=list)
    entry_price: Decimal | None = None
    stop_loss: Decimal | None = None
    take_profit: Decimal | None = None
    result_r: float | None = None
    outcome: TradeOutcome | None = None
    thesis: str | None = None
    review: str | None = None
    market_context: dict[str, Any] = Field(default_factory=dict)
    normalization_warnings: list[str] = Field(default_factory=list)
    missing_required_fields: list[str] = Field(default_factory=list)


class JournalRecordApproveRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    overrides: TradeDraftOverrides = Field(default_factory=TradeDraftOverrides)


class JournalRecordReviewResponse(BaseModel):
    id: uuid.UUID
    review_status: JournalReviewStatus


class JournalRecordApproveResponse(BaseModel):
    trade: TradeRead
    review_status: JournalReviewStatus
    idempotent: bool
