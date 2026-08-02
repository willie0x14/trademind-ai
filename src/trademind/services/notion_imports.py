from __future__ import annotations

import hashlib
import json
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from trademind.models.entities import ImportSession, JournalRecord
from trademind.models.enums import ImportSessionStatus, JournalReviewStatus, SourceType
from trademind.services.importers.notion import ParsedNotionRecord, parse_notion_export

NOTION_IMPORT_SOURCE_TYPE = "notion"


@dataclass(frozen=True)
class NotionImportResult:
    import_session: ImportSession
    record_count: int
    created_count: int
    duplicate_count: int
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
) -> NotionImportResult:
    import_hash = sha256_bytes(zip_bytes)
    existing_import = await db.scalar(
        select(ImportSession).where(
            ImportSession.user_id == user_id,
            ImportSession.source_type == NOTION_IMPORT_SOURCE_TYPE,
            ImportSession.source_hash == import_hash,
        )
    )
    if existing_import is not None:
        return NotionImportResult(
            import_session=existing_import,
            record_count=existing_import.record_count,
            created_count=0,
            duplicate_count=existing_import.record_count,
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
    for record, record_hash in zip(records, record_hashes, strict=True):
        if record_hash in existing_hashes:
            duplicate_count += 1
            continue

        source_path, source_record_key = split_source_record_key(record.source_path)
        db.add(
            JournalRecord(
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
        )
        existing_hashes.add(record_hash)
        created_count += 1

    import_session.status = ImportSessionStatus.COMPLETED
    import_session.record_count = len(records)
    import_session.completed_at = datetime.now(UTC)

    try:
        await db.commit()
    except Exception:
        await db.rollback()
        raise
    await db.refresh(import_session)

    return NotionImportResult(
        import_session=import_session,
        record_count=len(records),
        created_count=created_count,
        duplicate_count=duplicate_count,
        idempotent=False,
        warnings=warnings,
    )
