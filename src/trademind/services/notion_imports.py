from __future__ import annotations

import hashlib
import json
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from trademind.models.entities import ImportSession, JournalEvidence, JournalRecord
from trademind.models.enums import ImportSessionStatus, JournalReviewStatus, SourceType
from trademind.services.evidence_storage import (
    EvidenceStorage,
    get_evidence_storage,
)
from trademind.services.importers.notion import ParsedNotionRecord, parse_notion_export

NOTION_IMPORT_SOURCE_TYPE = "notion"


@dataclass(frozen=True)
class NotionImportResult:
    import_session: ImportSession
    record_count: int
    created_count: int
    duplicate_count: int
    evidence_count: int
    idempotent: bool
    warnings: list[str]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def journal_record_source_hash(record: ParsedNotionRecord) -> str:
    source_path, source_record_key = split_source_record_key(record.source_path)
    payload = {
        "content_type": record.content_type,
        "raw_fields": record.raw_fields,
        "source_path": source_path,
        "source_record_key": source_record_key,
        "text": record.text,
    }
    encoded = json.dumps(
        payload,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return sha256_bytes(encoded)


def split_source_record_key(source_path: str) -> tuple[str, str | None]:
    if "#row=" not in source_path:
        return source_path, None
    path, row = source_path.rsplit("#row=", 1)
    return path, f"row={row}"


async def import_notion_export(
    db: AsyncSession,
    *,
    user_id: uuid.UUID,
    filename: str,
    zip_bytes: bytes,
    storage: EvidenceStorage | None = None,
) -> NotionImportResult:
    evidence_storage = storage or get_evidence_storage()
    import_hash = sha256_bytes(zip_bytes)
    existing_import = await db.scalar(
        select(ImportSession).where(
            ImportSession.user_id == user_id,
            ImportSession.source_type == NOTION_IMPORT_SOURCE_TYPE,
            ImportSession.source_hash == import_hash,
        )
    )
    if existing_import is not None:
        evidence_count = await _count_import_evidence(db, user_id, existing_import.id)
        return NotionImportResult(
            import_session=existing_import,
            record_count=existing_import.record_count,
            created_count=0,
            duplicate_count=existing_import.record_count,
            evidence_count=evidence_count,
            idempotent=True,
            warnings=[],
        )

    records, warnings = parse_notion_export(zip_bytes)
    record_hashes = [journal_record_source_hash(record) for record in records]
    existing_records = await db.scalars(
        select(JournalRecord).where(
            JournalRecord.user_id == user_id,
            JournalRecord.source_hash.in_(record_hashes),
        )
    )
    existing_hashes = {record.source_hash for record in existing_records.all()}

    import_session = ImportSession(
        user_id=user_id,
        source_type=NOTION_IMPORT_SOURCE_TYPE,
        filename=filename,
        source_hash=import_hash,
        status=ImportSessionStatus.PROCESSING,
        record_count=0,
    )
    db.add(import_session)
    await db.flush()

    created_count = 0
    duplicate_count = 0
    evidence_count = 0
    newly_created_storage_paths: list[str] = []
    try:
        for record, record_hash in zip(records, record_hashes, strict=True):
            if record_hash in existing_hashes:
                duplicate_count += 1
                continue

            source_path, source_record_key = split_source_record_key(record.source_path)
            journal_record = JournalRecord(
                user_id=user_id,
                import_session_id=import_session.id,
                source_type=SourceType.NOTION_ZIP,
                source_ref=record.source_path,
                source_path=source_path,
                source_record_key=source_record_key,
                title=record.title[:500],
                raw_text=record.text,
                raw_fields=record.raw_fields,
                normalized_text=None,
                source_metadata={"content_type": record.content_type},
                source_hash=record_hash,
                review_status=JournalReviewStatus.PENDING,
            )
            db.add(journal_record)
            await db.flush()

            for evidence in record.evidence:
                stored = evidence_storage.save(
                    user_id=user_id,
                    import_session_id=import_session.id,
                    source_hash=evidence.source_hash,
                    filename=evidence.filename,
                    data=evidence.data,
                )
                if stored.created:
                    newly_created_storage_paths.append(stored.storage_path)
                db.add(
                    JournalEvidence(
                        user_id=user_id,
                        import_session_id=import_session.id,
                        journal_record_id=journal_record.id,
                        evidence_type=evidence.evidence_type,
                        filename=evidence.filename[:500],
                        content_type=evidence.content_type,
                        source_path=evidence.source_path[:1000],
                        storage_path=stored.storage_path,
                        source_hash=evidence.source_hash,
                        byte_size=evidence.byte_size,
                    )
                )
                evidence_count += 1

            existing_hashes.add(record_hash)
            created_count += 1

        import_session.status = ImportSessionStatus.COMPLETED
        import_session.record_count = len(records)
        import_session.completed_at = datetime.now(UTC)
        await db.commit()
    except Exception:
        await db.rollback()
        for storage_path in newly_created_storage_paths:
            evidence_storage.delete(storage_path)
        raise
    await db.refresh(import_session)

    return NotionImportResult(
        import_session=import_session,
        record_count=len(records),
        created_count=created_count,
        duplicate_count=duplicate_count,
        evidence_count=evidence_count,
        idempotent=False,
        warnings=warnings,
    )


async def _count_import_evidence(
    db: AsyncSession,
    user_id: uuid.UUID,
    import_session_id: uuid.UUID,
) -> int:
    count = await db.scalar(
        select(func.count(JournalEvidence.id)).where(
            JournalEvidence.user_id == user_id,
            JournalEvidence.import_session_id == import_session_id,
        )
    )
    return int(count or 0)
