"""journal evidence images

Revision ID: 0004_journal_evidence_images
Revises: 0003_journal_review_workflow
Create Date: 2026-08-02
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0004_journal_evidence_images"
down_revision: str | None = "0003_journal_review_workflow"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "journal_evidence",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("import_session_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("journal_record_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("evidence_type", sa.String(length=50), nullable=False),
        sa.Column("filename", sa.String(length=500), nullable=False),
        sa.Column("content_type", sa.String(length=120), nullable=False),
        sa.Column("source_path", sa.String(length=1000), nullable=False),
        sa.Column("storage_path", sa.String(length=1000), nullable=False),
        sa.Column("source_hash", sa.String(length=64), nullable=False),
        sa.Column("byte_size", sa.Integer(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["import_session_id"], ["import_sessions.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["journal_record_id"], ["journal_records.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "user_id",
            "journal_record_id",
            "source_hash",
            name="uq_journal_evidence_record_source_hash",
        ),
    )
    op.create_index("ix_journal_evidence_user_id", "journal_evidence", ["user_id"])
    op.create_index(
        "ix_journal_evidence_user_record",
        "journal_evidence",
        ["user_id", "journal_record_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_journal_evidence_user_record", table_name="journal_evidence")
    op.drop_index("ix_journal_evidence_user_id", table_name="journal_evidence")
    op.drop_table("journal_evidence")
