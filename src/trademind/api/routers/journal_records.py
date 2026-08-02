from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Query, Response, status
from sqlalchemy import select

from trademind.api.deps import CurrentUser, DbSession, EmbeddingProviderDep
from trademind.models.entities import JournalRecord
from trademind.models.enums import JournalReviewStatus
from trademind.schemas.imports import JournalRecordRead
from trademind.schemas.journal_records import (
    JournalRecordApproveRequest,
    JournalRecordApproveResponse,
    JournalRecordReviewResponse,
    NormalizedTradeDraft,
)
from trademind.schemas.trades import TradeRead
from trademind.services.journal_reviews import (
    approve_journal_record,
    ignore_journal_record,
    normalize_journal_record,
)

router = APIRouter(prefix="/journal-records", tags=["journal-records"])
ImportIdQuery = Annotated[uuid.UUID | None, Query()]
JournalRecordLimitQuery = Annotated[int, Query(ge=1, le=500)]
ReviewStatusQuery = Annotated[JournalReviewStatus | None, Query()]


@router.get("", response_model=list[JournalRecordRead])
async def list_journal_records(
    db: DbSession,
    current_user: CurrentUser,
    import_id: ImportIdQuery = None,
    review_status: ReviewStatusQuery = None,
    limit: JournalRecordLimitQuery = 100,
) -> list[JournalRecord]:
    stmt = select(JournalRecord).where(JournalRecord.user_id == current_user.id)
    if import_id is not None:
        stmt = stmt.where(JournalRecord.import_session_id == import_id)
    if review_status is not None:
        stmt = stmt.where(JournalRecord.review_status == review_status)

    rows = await db.scalars(stmt.order_by(JournalRecord.created_at.desc()).limit(limit))
    return list(rows.all())


@router.post("/{record_id}/normalize", response_model=NormalizedTradeDraft)
async def normalize_record(
    record_id: uuid.UUID,
    db: DbSession,
    current_user: CurrentUser,
) -> NormalizedTradeDraft:
    return await normalize_journal_record(db, user_id=current_user.id, record_id=record_id)


@router.post(
    "/{record_id}/approve",
    response_model=JournalRecordApproveResponse,
    status_code=status.HTTP_201_CREATED,
)
async def approve_record(
    record_id: uuid.UUID,
    payload: JournalRecordApproveRequest,
    db: DbSession,
    provider: EmbeddingProviderDep,
    current_user: CurrentUser,
    response: Response,
) -> JournalRecordApproveResponse:
    result = await approve_journal_record(
        db,
        user_id=current_user.id,
        record_id=record_id,
        overrides=payload.overrides,
        provider=provider,
    )
    if result.idempotent:
        response.status_code = status.HTTP_200_OK
    return JournalRecordApproveResponse(
        trade=TradeRead.model_validate(result.trade),
        review_status=result.review_status,
        idempotent=result.idempotent,
    )


@router.post("/{record_id}/ignore", response_model=JournalRecordReviewResponse)
async def ignore_record(
    record_id: uuid.UUID,
    db: DbSession,
    current_user: CurrentUser,
) -> JournalRecordReviewResponse:
    record = await ignore_journal_record(db, user_id=current_user.id, record_id=record_id)
    return JournalRecordReviewResponse(id=record.id, review_status=record.review_status)
