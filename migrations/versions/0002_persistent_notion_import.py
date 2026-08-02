"""persistent Notion import staging

Revision ID: 0002_persistent_notion_import
Revises: 0001_initial_schema
Create Date: 2026-08-02
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0002_persistent_notion_import"
down_revision: str | None = "0001_initial_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

import_session_status = postgresql.ENUM(
    "PROCESSING",
    "COMPLETED",
    "FAILED",
    name="import_session_status",
    create_type=False,
)
journal_review_status = postgresql.ENUM(
    "PENDING",
    "REVIEWED",
    "IGNORED",
    name="journal_review_status",
    create_type=False,
)


def upgrade() -> None:
    bind = op.get_bind()
    postgresql.ENUM(
        "PROCESSING",
        "COMPLETED",
        "FAILED",
        name="import_session_status",
    ).create(bind, checkfirst=True)
    postgresql.ENUM(
        "PENDING",
        "REVIEWED",
        "IGNORED",
        name="journal_review_status",
    ).create(bind, checkfirst=True)

    op.create_table(
        "import_sessions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("source_type", sa.String(length=80), nullable=False),
        sa.Column("filename", sa.String(length=500), nullable=False),
        sa.Column("source_hash", sa.String(length=64), nullable=False),
        sa.Column("status", import_session_status, nullable=False),
        sa.Column("record_count", sa.Integer(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "source_type", "source_hash", name="uq_import_source_hash"),
    )
    op.create_index("ix_import_sessions_user_created", "import_sessions", ["user_id", "created_at"])
    op.create_index("ix_import_sessions_user_id", "import_sessions", ["user_id"])

    op.add_column(
        "journal_records",
        sa.Column("import_session_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.add_column(
        "journal_records", sa.Column("source_path", sa.String(length=1000), nullable=True)
    )
    op.add_column(
        "journal_records", sa.Column("source_record_key", sa.String(length=500), nullable=True)
    )
    op.add_column(
        "journal_records",
        sa.Column("raw_fields", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )
    op.add_column("journal_records", sa.Column("source_hash", sa.String(length=64), nullable=True))
    op.add_column(
        "journal_records", sa.Column("review_status", journal_review_status, nullable=True)
    )

    op.execute(
        """
        UPDATE journal_records
        SET
            source_path = source_ref,
            raw_fields = '{}'::jsonb,
            source_hash = replace(id::text, '-', ''),
            review_status = 'PENDING'
        WHERE source_path IS NULL
        """
    )

    op.alter_column("journal_records", "raw_text", existing_type=sa.Text(), nullable=True)
    op.alter_column(
        "journal_records",
        "source_path",
        existing_type=sa.String(length=1000),
        nullable=False,
    )
    op.alter_column(
        "journal_records",
        "raw_fields",
        existing_type=postgresql.JSONB(astext_type=sa.Text()),
        nullable=False,
    )
    op.alter_column(
        "journal_records",
        "source_hash",
        existing_type=sa.String(length=64),
        nullable=False,
    )
    op.alter_column(
        "journal_records",
        "review_status",
        existing_type=journal_review_status,
        nullable=False,
    )

    op.drop_constraint("uq_journal_source", "journal_records", type_="unique")
    op.create_foreign_key(
        "fk_journal_records_import_session",
        "journal_records",
        "import_sessions",
        ["import_session_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_index("ix_journal_records_import_session", "journal_records", ["import_session_id"])
    op.create_unique_constraint(
        "uq_journal_records_user_source_hash",
        "journal_records",
        ["user_id", "source_hash"],
    )


def downgrade() -> None:
    op.drop_constraint("uq_journal_records_user_source_hash", "journal_records", type_="unique")
    op.drop_index("ix_journal_records_import_session", table_name="journal_records")
    op.drop_constraint("fk_journal_records_import_session", "journal_records", type_="foreignkey")
    op.create_unique_constraint(
        "uq_journal_source", "journal_records", ["user_id", "source_type", "source_ref"]
    )

    op.execute("UPDATE journal_records SET raw_text = '' WHERE raw_text IS NULL")
    op.alter_column("journal_records", "raw_text", existing_type=sa.Text(), nullable=False)
    op.drop_column("journal_records", "review_status")
    op.drop_column("journal_records", "source_hash")
    op.drop_column("journal_records", "raw_fields")
    op.drop_column("journal_records", "source_record_key")
    op.drop_column("journal_records", "source_path")
    op.drop_column("journal_records", "import_session_id")

    op.drop_index("ix_import_sessions_user_id", table_name="import_sessions")
    op.drop_index("ix_import_sessions_user_created", table_name="import_sessions")
    op.drop_table("import_sessions")

    journal_review_status.drop(op.get_bind(), checkfirst=True)
    import_session_status.drop(op.get_bind(), checkfirst=True)
