from __future__ import annotations

from fastapi import APIRouter, File, HTTPException, UploadFile, status

from trademind.schemas.imports import (
    NotionImportPreviewResponse,
    NotionRecordPreview,
)
from trademind.services.importers.notion import NotionImportError, parse_notion_export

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
