from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from trademind.models.enums import ImportSessionStatus, JournalReviewStatus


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


class NotionImportResponse(BaseModel):
    import_id: uuid.UUID
    status: ImportSessionStatus
    filename: str
    record_count: int
    created_count: int
    duplicate_count: int
    evidence_count: int
    idempotent: bool
    warnings: list[str] = Field(default_factory=list)


class ImportSessionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    source_type: str
    filename: str
    source_hash: str
    status: ImportSessionStatus
    record_count: int
    created_at: datetime
    completed_at: datetime | None


class JournalRecordRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    import_session_id: uuid.UUID | None
    source_type: str
    source_path: str
    source_record_key: str | None
    title: str
    raw_text: str | None
    raw_fields: dict[str, Any]
    normalized_data: dict[str, Any] | None
    normalization_warnings: list[str] | None
    source_hash: str
    review_status: JournalReviewStatus
    normalized_at: datetime | None
    reviewed_at: datetime | None
    created_at: datetime
    updated_at: datetime
