from __future__ import annotations

from enum import StrEnum


class SourceType(StrEnum):
    NOTION_ZIP = "notion_zip"
    CSV = "csv"
    MANUAL = "manual"


class ImportSessionStatus(StrEnum):
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class JournalReviewStatus(StrEnum):
    PENDING = "pending"
    REVIEWED = "reviewed"
    IGNORED = "ignored"


class TradeDirection(StrEnum):
    LONG = "long"
    SHORT = "short"


class TradeOutcome(StrEnum):
    WIN = "win"
    LOSS = "loss"
    BREAKEVEN = "breakeven"
    OPEN = "open"


class ConfidenceLabel(StrEnum):
    INSUFFICIENT = "insufficient"
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
