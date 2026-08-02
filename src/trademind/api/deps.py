from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from trademind.core.config import Settings, get_settings
from trademind.db.session import get_db
from trademind.models.entities import User
from trademind.services.embeddings import HashEmbeddingProvider
from trademind.services.evidence_storage import LocalEvidenceStorage, get_evidence_storage

DbSession = Annotated[AsyncSession, Depends(get_db)]
AppSettings = Annotated[Settings, Depends(get_settings)]


def get_embedding_provider(settings: AppSettings) -> HashEmbeddingProvider:
    if settings.embedding_provider != "hash":
        raise RuntimeError(
            "Only the local hash provider is wired in the scaffold. Add a provider adapter first."
        )
    return HashEmbeddingProvider(dimensions=settings.embedding_dimensions)


EmbeddingProviderDep = Annotated[HashEmbeddingProvider, Depends(get_embedding_provider)]
EvidenceStorageDep = Annotated[LocalEvidenceStorage, Depends(get_evidence_storage)]


async def get_current_user(
    db: DbSession,
    x_user_id: Annotated[str | None, Header(alias="X-User-Id")] = None,
) -> User:
    if x_user_id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing X-User-Id header.",
        )

    try:
        user_id = uuid.UUID(x_user_id)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid X-User-Id header.",
        ) from exc

    user = await db.scalar(select(User).where(User.id == user_id))
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authenticated user does not exist.",
        )
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]
