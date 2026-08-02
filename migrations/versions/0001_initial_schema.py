"""initial TradeMind schema

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-07-27
"""
from typing import Sequence, Union

from alembic import op
from trademind.db.vector import VECTOR
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0001_initial_schema"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

source_type = sa.Enum("NOTION_ZIP", "CSV", "MANUAL", name="source_type")
trade_direction = sa.Enum("LONG", "SHORT", name="trade_direction")
trade_outcome = sa.Enum("WIN", "LOSS", "BREAKEVEN", "OPEN", name="trade_outcome")
candidate_trade_direction = sa.Enum("LONG", "SHORT", name="candidate_trade_direction")
confidence_label = sa.Enum("INSUFFICIENT", "LOW", "MEDIUM", "HIGH", name="confidence_label")


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("email", sa.String(length=320), nullable=False),
        sa.Column("display_name", sa.String(length=120), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("email"),
    )
    op.create_table(
        "journal_records",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("source_type", source_type, nullable=False),
        sa.Column("source_ref", sa.String(length=500), nullable=False),
        sa.Column("title", sa.String(length=500), nullable=False),
        sa.Column("raw_text", sa.Text(), nullable=False),
        sa.Column("normalized_text", sa.Text(), nullable=True),
        sa.Column("source_metadata", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "source_type", "source_ref", name="uq_journal_source"),
    )
    op.create_index("ix_journal_records_user_id", "journal_records", ["user_id"])
    op.create_index("ix_journal_records_user_created", "journal_records", ["user_id", "created_at"])

    op.create_table(
        "trades",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("journal_record_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("asset", sa.String(length=50), nullable=False),
        sa.Column("direction", trade_direction, nullable=False),
        sa.Column("timeframe", sa.String(length=30), nullable=True),
        sa.Column("strategy", sa.String(length=120), nullable=True),
        sa.Column("setup_tags", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("mistake_tags", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("entry_time", sa.DateTime(timezone=True), nullable=True),
        sa.Column("exit_time", sa.DateTime(timezone=True), nullable=True),
        sa.Column("entry_price", sa.Numeric(30, 10), nullable=True),
        sa.Column("stop_loss", sa.Numeric(30, 10), nullable=True),
        sa.Column("take_profit", sa.Numeric(30, 10), nullable=True),
        sa.Column("quantity", sa.Numeric(30, 10), nullable=True),
        sa.Column("result_r", sa.Float(), nullable=True),
        sa.Column("pnl_amount", sa.Numeric(30, 10), nullable=True),
        sa.Column("outcome", trade_outcome, nullable=False),
        sa.Column("thesis", sa.Text(), nullable=True),
        sa.Column("review", sa.Text(), nullable=True),
        sa.Column("market_context", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["journal_record_id"], ["journal_records.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_trades_user_id", "trades", ["user_id"])
    op.create_index("ix_trades_user_asset_direction", "trades", ["user_id", "asset", "direction"])
    op.create_index("ix_trades_user_entry_time", "trades", ["user_id", "entry_time"])

    op.create_table(
        "trade_embeddings",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("trade_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("embedding", VECTOR(dim=1536), nullable=False),
        sa.Column("provider", sa.String(length=80), nullable=False),
        sa.Column("model", sa.String(length=120), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["trade_id"], ["trades.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("trade_id", name="uq_trade_embedding_trade"),
    )
    op.create_index("ix_trade_embeddings_user", "trade_embeddings", ["user_id"])

    op.create_table(
        "trading_rules",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("rule_type", sa.String(length=80), nullable=False),
        sa.Column("config", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_trading_rules_user_active", "trading_rules", ["user_id", "active"])

    op.create_table(
        "candidate_trades",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("asset", sa.String(length=50), nullable=False),
        sa.Column("direction", candidate_trade_direction, nullable=False),
        sa.Column("timeframe", sa.String(length=30), nullable=True),
        sa.Column("strategy", sa.String(length=120), nullable=True),
        sa.Column("setup_tags", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("thesis", sa.Text(), nullable=False),
        sa.Column("observed_signals", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("entry_price", sa.Numeric(30, 10), nullable=True),
        sa.Column("stop_loss", sa.Numeric(30, 10), nullable=True),
        sa.Column("take_profit", sa.Numeric(30, 10), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_candidate_trades_user_created", "candidate_trades", ["user_id", "created_at"])

    op.create_table(
        "candidate_checks",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("candidate_trade_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("sample_size", sa.Integer(), nullable=False),
        sa.Column("decisive_sample_size", sa.Integer(), nullable=False),
        sa.Column("effective_sample_size", sa.Float(), nullable=False),
        sa.Column("raw_win_rate", sa.Float(), nullable=True),
        sa.Column("estimated_win_rate", sa.Float(), nullable=True),
        sa.Column("interval_low", sa.Float(), nullable=True),
        sa.Column("interval_high", sa.Float(), nullable=True),
        sa.Column("average_r", sa.Float(), nullable=True),
        sa.Column("expectancy_r", sa.Float(), nullable=True),
        sa.Column("confidence", confidence_label, nullable=False),
        sa.Column("matched_trade_ids", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("rule_violations", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("explanation", sa.Text(), nullable=False),
        sa.Column("calculation_version", sa.String(length=50), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["candidate_trade_id"], ["candidate_trades.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_candidate_checks_user_created", "candidate_checks", ["user_id", "created_at"])


def downgrade() -> None:
    op.drop_table("candidate_checks")
    op.drop_table("candidate_trades")
    op.drop_table("trading_rules")
    op.drop_table("trade_embeddings")
    op.drop_table("trades")
    op.drop_table("journal_records")
    op.drop_table("users")
    confidence_label.drop(op.get_bind(), checkfirst=True)
    candidate_trade_direction.drop(op.get_bind(), checkfirst=True)
    trade_outcome.drop(op.get_bind(), checkfirst=True)
    trade_direction.drop(op.get_bind(), checkfirst=True)
    source_type.drop(op.get_bind(), checkfirst=True)
