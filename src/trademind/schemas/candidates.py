from __future__ import annotations

import uuid
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from trademind.models.enums import ConfidenceLabel, TradeDirection, TradeOutcome


class CandidateTradeInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    asset: str = Field(min_length=1, max_length=50)
    direction: TradeDirection
    timeframe: str | None = Field(default=None, max_length=30)
    strategy: str | None = Field(default=None, max_length=120)
    setup_tags: list[str] = Field(default_factory=list)
    thesis: str = Field(min_length=1, max_length=10_000)
    observed_signals: dict[str, Any] = Field(default_factory=dict)
    entry_price: Decimal | None = None
    stop_loss: Decimal | None = None
    take_profit: Decimal | None = None
    top_k: int | None = Field(default=None, ge=1, le=100)

    @field_validator("asset")
    @classmethod
    def normalize_asset(cls, value: str) -> str:
        return value.strip().upper()


class MatchedTrade(BaseModel):
    trade_id: uuid.UUID
    asset: str
    direction: TradeDirection
    outcome: TradeOutcome
    result_r: float | None
    similarity: float
    setup_tags: list[str]
    mistake_tags: list[str]


class CandidateCheckResponse(BaseModel):
    check_id: uuid.UUID
    candidate_trade_id: uuid.UUID
    sample_size: int
    decisive_sample_size: int
    effective_sample_size: float
    raw_win_rate: float | None
    estimated_win_rate: float | None
    interval_low: float | None
    interval_high: float | None
    average_r: float | None
    expectancy_r: float | None
    confidence: ConfidenceLabel
    matched_trades: list[MatchedTrade]
    warnings: list[str]
    explanation: str
    calculation_version: str
