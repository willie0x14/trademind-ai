from __future__ import annotations

import uuid

from fastapi import APIRouter, File, HTTPException, Response, UploadFile, status
from sqlalchemy import select

from trademind.api.deps import CurrentUser, DbSession, EvidenceStorageDep
from trademind.models.entities import ImportSession
from trademind.schemas.imports import (
    ImportSessionRead,
    NotionImportPreviewResponse,
    NotionImportResponse,
    NotionRecordPreview,
)
from trademind.services.importers.notion import NotionImportError, parse_notion_export
from trademind.services.notion_imports import (
    NOTION_IMPORT_SOURCE_TYPE,
    import_notion_export,
)

router = APIRouter(prefix="/imports", tags=["imports"])
NOTION_ZIP_FILE = File(...)


@router.post("/notion/preview", response_model=NotionImportPreviewResponse)
async def preview_notion_export(file: UploadFile = NOTION_ZIP_FILE) -> NotionImportPreviewResponse:
    filename = file.filename or "notion-export.zip"
    if not filename.lower().endswith(".zip"):
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Expected a Notion ZIP export.",
        )

    try:
        records, warnings = parse_notion_export(await file.read())
    except NotionImportError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    previews = [
        NotionRecordPreview(
            source_path=record.source_path,
            title=record.title,
            text_preview=record.text[:500],
            character_count=len(record.text),
            content_type=record.content_type,
            raw_fields=record.raw_fields,
        )
        for record in records[:100]
    ]
    if len(records) > 100:
        warnings.append("Preview response shows the first 100 records only.")

    return NotionImportPreviewResponse(
        filename=filename,
        record_count=len(records),
        records=previews,
        warnings=warnings,
    )


@router.post("/notion", response_model=NotionImportResponse, status_code=status.HTTP_201_CREATED)
async def import_notion_zip(
    db: DbSession,
    current_user: CurrentUser,
    storage: EvidenceStorageDep,
    response: Response,
    file: UploadFile = NOTION_ZIP_FILE,
) -> NotionImportResponse:
    filename = file.filename or "notion-export.zip"
    if not filename.lower().endswith(".zip"):
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Expected a Notion ZIP export.",
        )

    try:
        result = await import_notion_export(
            db,
            user_id=current_user.id,
            filename=filename,
            zip_bytes=await file.read(),
            storage=storage,
        )
    except NotionImportError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    if result.idempotent:
        response.status_code = status.HTTP_200_OK

    return NotionImportResponse(
        import_id=result.import_session.id,
        status=result.import_session.status,
        filename=result.import_session.filename,
        record_count=result.record_count,
        created_count=result.created_count,
        duplicate_count=result.duplicate_count,
        evidence_count=result.evidence_count,
        idempotent=result.idempotent,
        warnings=result.warnings,
    )


@router.get("", response_model=list[ImportSessionRead])
async def list_imports(
    db: DbSession,
    current_user: CurrentUser,
) -> list[ImportSession]:
    rows = await db.scalars(
        select(ImportSession)
        .where(ImportSession.user_id == current_user.id)
        .order_by(ImportSession.created_at.desc())
    )
    return list(rows.all())


@router.get("/{import_id}", response_model=ImportSessionRead)
async def get_import(
    import_id: uuid.UUID,
    db: DbSession,
    current_user: CurrentUser,
) -> ImportSession:
    import_session = await db.scalar(
        select(ImportSession).where(
            ImportSession.id == import_id,
            ImportSession.user_id == current_user.id,
            ImportSession.source_type == NOTION_IMPORT_SOURCE_TYPE,
        )
    )
    if import_session is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Import not found.")
    return import_session
