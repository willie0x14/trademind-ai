from __future__ import annotations

import uuid

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from trademind.models.entities import JournalEvidence, JournalRecord


async def list_record_evidence(
    db: AsyncSession,
    *,
    user_id: uuid.UUID,
    record_id: uuid.UUID,
) -> list[JournalEvidence]:
    record = await db.scalar(
        select(JournalRecord).where(
            JournalRecord.id == record_id,
            JournalRecord.user_id == user_id,
        )
    )
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Journal record not found.",
        )

    rows = await db.scalars(
        select(JournalEvidence)
        .where(
            JournalEvidence.user_id == user_id,
            JournalEvidence.journal_record_id == record_id,
        )
        .order_by(JournalEvidence.created_at.asc())
    )
    return list(rows.all())


async def get_record_evidence(
    db: AsyncSession,
    *,
    user_id: uuid.UUID,
    record_id: uuid.UUID,
    evidence_id: uuid.UUID,
) -> JournalEvidence:
    record = await db.scalar(
        select(JournalRecord).where(
            JournalRecord.id == record_id,
            JournalRecord.user_id == user_id,
        )
    )
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Journal record not found.",
        )

    evidence = await db.scalar(
        select(JournalEvidence).where(
            JournalEvidence.id == evidence_id,
            JournalEvidence.user_id == user_id,
            JournalEvidence.journal_record_id == record_id,
        )
    )
    if evidence is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Evidence not found.")
    return evidence
