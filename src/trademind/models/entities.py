from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from trademind.db.base import Base
from trademind.db.vector import VECTOR
from trademind.models.enums import (
    ConfidenceLabel,
    ImportSessionStatus,
    JournalReviewStatus,
    SourceType,
    TradeDirection,
    TradeOutcome,
)

EMBEDDING_DIMENSIONS = 1536


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class User(TimestampMixin, Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(String(320), unique=True, nullable=False)
    display_name: Mapped[str | None] = mapped_column(String(120))


class ImportSession(Base):
    __tablename__ = "import_sessions"
    __table_args__ = (
        UniqueConstraint("user_id", "source_type", "source_hash", name="uq_import_source_hash"),
        Index("ix_import_sessions_user_created", "user_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    source_type: Mapped[str] = mapped_column(String(80), nullable=False)
    filename: Mapped[str] = mapped_column(String(500), nullable=False)
    source_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[ImportSessionStatus] = mapped_column(
        Enum(ImportSessionStatus, name="import_session_status"), nullable=False
    )
    record_count: Mapped[int] = mapped_column(default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    journal_records: Mapped[list[JournalRecord]] = relationship(back_populates="import_session")
    evidence_items: Mapped[list[JournalEvidence]] = relationship(back_populates="import_session")


class JournalRecord(TimestampMixin, Base):
    __tablename__ = "journal_records"
    __table_args__ = (
        Index("ix_journal_records_user_created", "user_id", "created_at"),
        Index("ix_journal_records_import_session", "import_session_id"),
        UniqueConstraint("user_id", "source_hash", name="uq_journal_records_user_source_hash"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    import_session_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("import_sessions.id", ondelete="CASCADE")
    )
    source_type: Mapped[SourceType] = mapped_column(
        Enum(SourceType, name="source_type"), nullable=False
    )
    source_ref: Mapped[str] = mapped_column(String(500), nullable=False)
    source_path: Mapped[str] = mapped_column(String(1000), nullable=False)
    source_record_key: Mapped[str | None] = mapped_column(String(500))
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    raw_text: Mapped[str | None] = mapped_column(Text)
    raw_fields: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    normalized_text: Mapped[str | None] = mapped_column(Text)
    source_metadata: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    source_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    review_status: Mapped[JournalReviewStatus] = mapped_column(
        Enum(JournalReviewStatus, name="journal_review_status"), nullable=False
    )
    normalized_data: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    normalization_warnings: Mapped[list[str] | None] = mapped_column(JSONB)
    normalized_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    import_session: Mapped[ImportSession | None] = relationship(back_populates="journal_records")
    trades: Mapped[list[Trade]] = relationship(back_populates="journal_record")
    evidence_items: Mapped[list[JournalEvidence]] = relationship(back_populates="journal_record")

    @property
    def evidence(self) -> list[JournalEvidence]:
        return self.evidence_items


class JournalEvidence(TimestampMixin, Base):
    __tablename__ = "journal_evidence"
    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "journal_record_id",
            "source_hash",
            name="uq_journal_evidence_record_source_hash",
        ),
        Index("ix_journal_evidence_user_record", "user_id", "journal_record_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    import_session_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("import_sessions.id", ondelete="CASCADE"), nullable=False
    )
    journal_record_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("journal_records.id", ondelete="CASCADE"), nullable=False
    )
    evidence_type: Mapped[str] = mapped_column(String(50), nullable=False)
    filename: Mapped[str] = mapped_column(String(500), nullable=False)
    content_type: Mapped[str] = mapped_column(String(120), nullable=False)
    source_path: Mapped[str] = mapped_column(String(1000), nullable=False)
    storage_path: Mapped[str] = mapped_column(String(1000), nullable=False)
    source_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    byte_size: Mapped[int] = mapped_column(nullable=False)

    import_session: Mapped[ImportSession] = relationship(back_populates="evidence_items")
    journal_record: Mapped[JournalRecord] = relationship(back_populates="evidence_items")


class Trade(TimestampMixin, Base):
    __tablename__ = "trades"
    __table_args__ = (
        Index("ix_trades_user_asset_direction", "user_id", "asset", "direction"),
        Index("ix_trades_user_entry_time", "user_id", "entry_time"),
        UniqueConstraint("journal_record_id", name="uq_trades_journal_record"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    journal_record_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("journal_records.id", ondelete="SET NULL")
    )
    asset: Mapped[str] = mapped_column(String(50), nullable=False)
    direction: Mapped[TradeDirection] = mapped_column(
        Enum(TradeDirection, name="trade_direction"), nullable=False
    )
    timeframe: Mapped[str | None] = mapped_column(String(30))
    strategy: Mapped[str | None] = mapped_column(String(120))
    setup_tags: Mapped[list[str]] = mapped_column(JSONB, default=list, nullable=False)
    mistake_tags: Mapped[list[str]] = mapped_column(JSONB, default=list, nullable=False)
    entry_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    exit_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    entry_price: Mapped[Decimal | None] = mapped_column(Numeric(30, 10))
    stop_loss: Mapped[Decimal | None] = mapped_column(Numeric(30, 10))
    take_profit: Mapped[Decimal | None] = mapped_column(Numeric(30, 10))
    quantity: Mapped[Decimal | None] = mapped_column(Numeric(30, 10))
    result_r: Mapped[float | None] = mapped_column(Float)
    pnl_amount: Mapped[Decimal | None] = mapped_column(Numeric(30, 10))
    outcome: Mapped[TradeOutcome] = mapped_column(
        Enum(TradeOutcome, name="trade_outcome"), nullable=False
    )
    thesis: Mapped[str | None] = mapped_column(Text)
    review: Mapped[str | None] = mapped_column(Text)
    market_context: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)

    journal_record: Mapped[JournalRecord | None] = relationship(back_populates="trades")
    vector: Mapped[TradeEmbedding | None] = relationship(
        back_populates="trade", cascade="all, delete-orphan", uselist=False
    )


class TradeEmbedding(TimestampMixin, Base):
    __tablename__ = "trade_embeddings"
    __table_args__ = (
        UniqueConstraint("trade_id", name="uq_trade_embedding_trade"),
        Index("ix_trade_embeddings_user", "user_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    trade_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("trades.id", ondelete="CASCADE"), nullable=False
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    content: Mapped[str] = mapped_column(Text, nullable=False)
    embedding: Mapped[list[float]] = mapped_column(VECTOR(EMBEDDING_DIMENSIONS), nullable=False)
    provider: Mapped[str] = mapped_column(String(80), nullable=False)
    model: Mapped[str] = mapped_column(String(120), nullable=False)

    trade: Mapped[Trade] = relationship(back_populates="vector")


class TradingRule(TimestampMixin, Base):
    __tablename__ = "trading_rules"
    __table_args__ = (Index("ix_trading_rules_user_active", "user_id", "active"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    rule_type: Mapped[str] = mapped_column(String(80), nullable=False)
    config: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    active: Mapped[bool] = mapped_column(default=True, nullable=False)


class CandidateTrade(TimestampMixin, Base):
    __tablename__ = "candidate_trades"
    __table_args__ = (Index("ix_candidate_trades_user_created", "user_id", "created_at"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    asset: Mapped[str] = mapped_column(String(50), nullable=False)
    direction: Mapped[TradeDirection] = mapped_column(
        Enum(TradeDirection, name="candidate_trade_direction"), nullable=False
    )
    timeframe: Mapped[str | None] = mapped_column(String(30))
    strategy: Mapped[str | None] = mapped_column(String(120))
    setup_tags: Mapped[list[str]] = mapped_column(JSONB, default=list, nullable=False)
    thesis: Mapped[str] = mapped_column(Text, nullable=False)
    observed_signals: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    entry_price: Mapped[Decimal | None] = mapped_column(Numeric(30, 10))
    stop_loss: Mapped[Decimal | None] = mapped_column(Numeric(30, 10))
    take_profit: Mapped[Decimal | None] = mapped_column(Numeric(30, 10))


class CandidateCheck(TimestampMixin, Base):
    __tablename__ = "candidate_checks"
    __table_args__ = (Index("ix_candidate_checks_user_created", "user_id", "created_at"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    candidate_trade_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("candidate_trades.id", ondelete="CASCADE"), nullable=False
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    sample_size: Mapped[int] = mapped_column(nullable=False)
    decisive_sample_size: Mapped[int] = mapped_column(nullable=False)
    effective_sample_size: Mapped[float] = mapped_column(Float, nullable=False)
    raw_win_rate: Mapped[float | None] = mapped_column(Float)
    estimated_win_rate: Mapped[float | None] = mapped_column(Float)
    interval_low: Mapped[float | None] = mapped_column(Float)
    interval_high: Mapped[float | None] = mapped_column(Float)
    average_r: Mapped[float | None] = mapped_column(Float)
    expectancy_r: Mapped[float | None] = mapped_column(Float)
    confidence: Mapped[ConfidenceLabel] = mapped_column(
        Enum(ConfidenceLabel, name="confidence_label"), nullable=False
    )
    matched_trade_ids: Mapped[list[str]] = mapped_column(JSONB, default=list, nullable=False)
    rule_violations: Mapped[list[str]] = mapped_column(JSONB, default=list, nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    calculation_version: Mapped[str] = mapped_column(String(50), nullable=False)
