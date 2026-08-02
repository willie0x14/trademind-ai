from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from fastapi import HTTPException, status
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from trademind.models.entities import JournalRecord, Trade
from trademind.models.enums import JournalReviewStatus
from trademind.schemas.journal_records import (
    NormalizedTradeDraft,
    TradeDraftOverrides,
    TradeDraftPatch,
)
from trademind.schemas.trades import TradeCreate
from trademind.services.embeddings import EmbeddingProvider
from trademind.services.journal_normalizer import JournalRecordNormalizer
from trademind.services.trades import add_trade_with_embedding


@dataclass(frozen=True)
class ApprovalResult:
    trade: Trade
    review_status: JournalReviewStatus
    idempotent: bool


async def get_owned_journal_record(
    db: AsyncSession,
    *,
    user_id: uuid.UUID,
    record_id: uuid.UUID,
) -> JournalRecord:
    record = await db.scalar(
        select(JournalRecord).where(JournalRecord.id == record_id, JournalRecord.user_id == user_id)
    )
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Journal record not found.",
        )
    return record


async def normalize_journal_record(
    db: AsyncSession,
    *,
    user_id: uuid.UUID,
    record_id: uuid.UUID,
    normalizer: JournalRecordNormalizer | None = None,
) -> NormalizedTradeDraft:
    record = await get_owned_journal_record(db, user_id=user_id, record_id=record_id)
    if record.review_status != JournalReviewStatus.PENDING:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Journal record is already {record.review_status.value}.",
        )
    if record.normalized_data is not None:
        return _stored_draft(record)

    draft = (normalizer or JournalRecordNormalizer()).normalize(record)
    record.normalized_data = draft.model_dump(mode="json")
    record.normalization_warnings = draft.normalization_warnings
    record.normalized_at = datetime.now(UTC)
    await db.commit()
    await db.refresh(record)
    return draft


async def update_journal_record_draft(
    db: AsyncSession,
    *,
    user_id: uuid.UUID,
    record_id: uuid.UUID,
    patch: TradeDraftPatch,
    normalizer: JournalRecordNormalizer | None = None,
) -> NormalizedTradeDraft:
    record = await get_owned_journal_record(db, user_id=user_id, record_id=record_id)
    if record.review_status != JournalReviewStatus.PENDING:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Journal record is already {record.review_status.value}.",
        )

    draft = _stored_draft(record) if record.normalized_data is not None else (
        normalizer or JournalRecordNormalizer()
    ).normalize(record)
    draft_data = draft.model_dump(mode="json")
    patch_data = patch.model_dump(mode="json", exclude_unset=True)
    if "market_context" in patch_data and patch_data["market_context"] is not None:
        patch_data["market_context"] = {
            **(draft_data.get("market_context") or {}),
            **patch_data["market_context"],
        }
    draft_data.update(patch_data)

    updated_draft = NormalizedTradeDraft.model_validate(draft_data)
    updated_draft.missing_required_fields = _missing_required_fields(
        _draft_to_payload_data(updated_draft)
    )
    record.normalized_data = updated_draft.model_dump(mode="json")
    record.normalization_warnings = updated_draft.normalization_warnings
    record.normalized_at = record.normalized_at or datetime.now(UTC)
    await db.commit()
    await db.refresh(record)
    return updated_draft


async def approve_journal_record(
    db: AsyncSession,
    *,
    user_id: uuid.UUID,
    record_id: uuid.UUID,
    overrides: TradeDraftOverrides,
    provider: EmbeddingProvider,
    normalizer: JournalRecordNormalizer | None = None,
) -> ApprovalResult:
    record = await get_owned_journal_record(db, user_id=user_id, record_id=record_id)
    existing_trade = await db.scalar(
        select(Trade).where(Trade.journal_record_id == record.id, Trade.user_id == user_id)
    )
    if existing_trade is not None:
        return ApprovalResult(
            trade=existing_trade,
            review_status=JournalReviewStatus.REVIEWED,
            idempotent=True,
        )
    if record.review_status != JournalReviewStatus.PENDING:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Journal record is already {record.review_status.value}.",
        )

    draft = _stored_draft(record) if record.normalized_data is not None else (
        normalizer or JournalRecordNormalizer()
    ).normalize(record)
    payload_data = _draft_to_payload_data(draft)
    payload_data.update(overrides.model_dump(exclude_none=True))
    payload_data["market_context"] = {
        **(draft.market_context or {}),
        **(overrides.market_context or {}),
    }

    missing_required_fields = _missing_required_fields(payload_data)
    if missing_required_fields:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={"missing_required_fields": missing_required_fields},
        )

    try:
        payload = TradeCreate.model_validate(payload_data)
    except ValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={"errors": exc.errors(), "missing_required_fields": missing_required_fields},
        ) from exc

    trade = await add_trade_with_embedding(
        db,
        user_id=user_id,
        payload=payload,
        provider=provider,
        journal_record_id=record.id,
    )

    now = datetime.now(UTC)
    if record.normalized_data is None:
        record.normalized_data = draft.model_dump(mode="json")
    record.normalization_warnings = draft.normalization_warnings
    record.normalized_at = record.normalized_at or now
    record.review_status = JournalReviewStatus.REVIEWED
    record.reviewed_at = now

    try:
        await db.commit()
    except Exception:
        await db.rollback()
        raise
    await db.refresh(trade)
    return ApprovalResult(
        trade=trade,
        review_status=JournalReviewStatus.REVIEWED,
        idempotent=False,
    )


async def ignore_journal_record(
    db: AsyncSession,
    *,
    user_id: uuid.UUID,
    record_id: uuid.UUID,
) -> JournalRecord:
    record = await get_owned_journal_record(db, user_id=user_id, record_id=record_id)
    if record.review_status != JournalReviewStatus.PENDING:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Journal record is already {record.review_status.value}.",
        )
    record.review_status = JournalReviewStatus.IGNORED
    record.reviewed_at = datetime.now(UTC)
    await db.commit()
    await db.refresh(record)
    return record


def _draft_to_payload_data(draft: NormalizedTradeDraft) -> dict[str, Any]:
    return {
        "asset": draft.asset,
        "direction": draft.direction,
        "timeframe": draft.timeframe,
        "strategy": draft.strategy,
        "setup_tags": draft.setup_tags,
        "mistake_tags": draft.mistake_tags,
        "entry_price": draft.entry_price,
        "stop_loss": draft.stop_loss,
        "take_profit": draft.take_profit,
        "result_r": draft.result_r,
        "outcome": draft.outcome,
        "thesis": draft.thesis,
        "review": draft.review,
        "market_context": draft.market_context,
    }


def _missing_required_fields(payload_data: dict[str, Any]) -> list[str]:
    required = ("asset", "direction", "outcome")
    return [field for field in required if payload_data.get(field) is None]


def _stored_draft(record: JournalRecord) -> NormalizedTradeDraft:
    data = dict(record.normalized_data or {})
    data.setdefault("source_journal_record_id", record.id)
    if record.normalization_warnings is not None:
        data["normalization_warnings"] = record.normalization_warnings
    draft = NormalizedTradeDraft.model_validate(data)
    draft.missing_required_fields = _missing_required_fields(_draft_to_payload_data(draft))
    return draft
