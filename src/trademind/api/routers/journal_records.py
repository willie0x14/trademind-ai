from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Query
from sqlalchemy import select

from trademind.api.deps import CurrentUser, DbSession
from trademind.models.entities import JournalRecord
from trademind.schemas.imports import JournalRecordRead

router = APIRouter(prefix="/journal-records", tags=["journal-records"])
ImportIdQuery = Annotated[uuid.UUID | None, Query()]
JournalRecordLimitQuery = Annotated[int, Query(ge=1, le=500)]


@router.get("", response_model=list[JournalRecordRead])
async def list_journal_records(
    db: DbSession,
    current_user: CurrentUser,
    import_id: ImportIdQuery = None,
    limit: JournalRecordLimitQuery = 100,
) -> list[JournalRecord]:
    stmt = select(JournalRecord).where(JournalRecord.user_id == current_user.id)
    if import_id is not None:
        stmt = stmt.where(JournalRecord.import_session_id == import_id)

    rows = await db.scalars(stmt.order_by(JournalRecord.created_at.desc()).limit(limit))
    return list(rows.all())
