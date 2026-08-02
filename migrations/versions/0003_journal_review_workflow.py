"""journal review workflow

Revision ID: 0003_journal_review_workflow
Revises: 0002_persistent_notion_import
Create Date: 2026-08-02
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0003_journal_review_workflow"
down_revision: str | None = "0002_persistent_notion_import"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "journal_records",
        sa.Column("normalized_data", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )
    op.add_column(
        "journal_records",
        sa.Column("normalization_warnings", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )
    op.add_column("journal_records", sa.Column("normalized_at", sa.DateTime(timezone=True)))
    op.add_column("journal_records", sa.Column("reviewed_at", sa.DateTime(timezone=True)))
    op.create_unique_constraint("uq_trades_journal_record", "trades", ["journal_record_id"])


def downgrade() -> None:
    op.drop_constraint("uq_trades_journal_record", "trades", type_="unique")
    op.drop_column("journal_records", "reviewed_at")
    op.drop_column("journal_records", "normalized_at")
    op.drop_column("journal_records", "normalization_warnings")
    op.drop_column("journal_records", "normalized_data")
