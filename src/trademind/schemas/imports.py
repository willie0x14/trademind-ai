from __future__ import annotations

from pydantic import BaseModel, Field


class NotionRecordPreview(BaseModel):
    source_path: str
    title: str
    text_preview: str
    character_count: int
    content_type: str = "text"
    raw_fields: dict[str, str] = Field(default_factory=dict)


class NotionImportPreviewResponse(BaseModel):
    filename: str
    record_count: int
    records: list[NotionRecordPreview] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
