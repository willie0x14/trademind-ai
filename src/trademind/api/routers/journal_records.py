from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Response, status
from fastapi.responses import FileResponse
from sqlalchemy import func, select

from trademind.api.deps import CurrentUser, DbSession, EmbeddingProviderDep, EvidenceStorageDep
from trademind.models.entities import JournalRecord
from trademind.models.enums import JournalReviewStatus
from trademind.schemas.journal_records import (
    JournalEvidenceRead,
    JournalRecordApproveRequest,
    JournalRecordApproveResponse,
    JournalRecordDetail,
    JournalRecordListResponse,
    JournalRecordReviewResponse,
    JournalRecordSummary,
    NormalizedTradeDraft,
    TradeDraftPatch,
)
from trademind.schemas.trades import TradeRead
from trademind.services.journal_evidence import get_record_evidence, list_record_evidence
from trademind.services.journal_reviews import (
    approve_journal_record,
    get_owned_journal_record,
    ignore_journal_record,
    normalize_journal_record,
    update_journal_record_draft,
)

router = APIRouter(prefix="/journal-records", tags=["journal-records"])
ImportIdQuery = Annotated[uuid.UUID | None, Query()]
JournalRecordLimitQuery = Annotated[int, Query(ge=1, le=100)]
JournalRecordOffsetQuery = Annotated[int, Query(ge=0)]
ReviewStatusQuery = Annotated[JournalReviewStatus | None, Query()]


@router.get("", response_model=JournalRecordListResponse)
async def list_journal_records(
    db: DbSession,
    current_user: CurrentUser,
    import_id: ImportIdQuery = None,
    review_status: ReviewStatusQuery = None,
    limit: JournalRecordLimitQuery = 20,
    offset: JournalRecordOffsetQuery = 0,
) -> JournalRecordListResponse:
    stmt = select(JournalRecord).where(JournalRecord.user_id == current_user.id)
    if import_id is not None:
        stmt = stmt.where(JournalRecord.import_session_id == import_id)
    if review_status is not None:
        stmt = stmt.where(JournalRecord.review_status == review_status)

    total_result = await db.execute(select(func.count()).select_from(stmt.subquery()))
    rows = await db.scalars(
        stmt.order_by(JournalRecord.created_at.desc()).limit(limit).offset(offset)
    )
    return JournalRecordListResponse(
        items=[
            JournalRecordSummary(
                id=record.id,
                import_session_id=record.import_session_id,
                source_type=record.source_type,
                source_path=record.source_path,
                source_record_key=record.source_record_key,
                title=record.title,
                review_status=record.review_status,
                normalized_summary=_normalized_summary(record.normalized_data),
                normalized_at=record.normalized_at,
                reviewed_at=record.reviewed_at,
                created_at=record.created_at,
                updated_at=record.updated_at,
            )
            for record in rows.all()
        ],
        total=total_result.scalar_one(),
        limit=limit,
        offset=offset,
    )


@router.get("/{record_id}", response_model=JournalRecordDetail)
async def get_journal_record(
    record_id: uuid.UUID,
    db: DbSession,
    current_user: CurrentUser,
) -> JournalRecord:
    return await get_owned_journal_record(db, user_id=current_user.id, record_id=record_id)


@router.get("/{record_id}/evidence", response_model=list[JournalEvidenceRead])
async def list_evidence(
    record_id: uuid.UUID,
    db: DbSession,
    current_user: CurrentUser,
) -> list[JournalEvidenceRead]:
    evidence_items = await list_record_evidence(db, user_id=current_user.id, record_id=record_id)
    return [JournalEvidenceRead.model_validate(evidence) for evidence in evidence_items]


@router.get("/{record_id}/evidence/{evidence_id}")
async def download_evidence(
    record_id: uuid.UUID,
    evidence_id: uuid.UUID,
    db: DbSession,
    current_user: CurrentUser,
    storage: EvidenceStorageDep,
) -> FileResponse:
    evidence = await get_record_evidence(
        db,
        user_id=current_user.id,
        record_id=record_id,
        evidence_id=evidence_id,
    )
    try:
        image_path = storage.path_for(evidence.storage_path)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Evidence not found.",
        ) from exc
    if not image_path.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Evidence not found.")
    return FileResponse(image_path, media_type=evidence.content_type, filename=evidence.filename)


@router.post("/{record_id}/normalize", response_model=NormalizedTradeDraft)
async def normalize_record(
    record_id: uuid.UUID,
    db: DbSession,
    current_user: CurrentUser,
) -> NormalizedTradeDraft:
    return await normalize_journal_record(db, user_id=current_user.id, record_id=record_id)


@router.patch("/{record_id}/draft", response_model=NormalizedTradeDraft)
async def update_record_draft(
    record_id: uuid.UUID,
    payload: TradeDraftPatch,
    db: DbSession,
    current_user: CurrentUser,
) -> NormalizedTradeDraft:
    return await update_journal_record_draft(
        db,
        user_id=current_user.id,
        record_id=record_id,
        patch=payload,
    )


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


def _normalized_summary(normalized_data: dict[str, object] | None) -> dict[str, object] | None:
    if normalized_data is None:
        return None
    summary_fields = (
        "asset",
        "direction",
        "timeframe",
        "strategy",
        "outcome",
        "result_r",
        "setup_tags",
        "mistake_tags",
        "missing_required_fields",
    )
    return {
        field: normalized_data.get(field)
        for field in summary_fields
        if field in normalized_data
    }
