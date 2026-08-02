from __future__ import annotations

import os
import tempfile
import uuid
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Protocol

from trademind.core.config import get_settings


@dataclass(frozen=True)
class StoredEvidence:
    storage_path: str
    created: bool


class EvidenceStorage(Protocol):
    def save(
        self,
        *,
        user_id: uuid.UUID,
        import_session_id: uuid.UUID,
        source_hash: str,
        filename: str,
        data: bytes,
    ) -> StoredEvidence:
        ...

    def path_for(self, storage_path: str) -> Path:
        ...

    def delete(self, storage_path: str) -> None:
        ...


class LocalEvidenceStorage:
    def __init__(self, *, root: Path | str) -> None:
        self.root = Path(root)

    def save(
        self,
        *,
        user_id: uuid.UUID,
        import_session_id: uuid.UUID,
        source_hash: str,
        filename: str,
        data: bytes,
    ) -> StoredEvidence:
        suffix = PurePosixPath(filename).suffix.lower()
        relative_path = PurePosixPath(
            str(user_id),
            str(import_session_id),
            f"{source_hash}{suffix}",
        )
        target = self.path_for(str(relative_path))
        if target.exists():
            return StoredEvidence(storage_path=str(relative_path), created=False)

        target.parent.mkdir(parents=True, exist_ok=True)
        fd, temp_name = tempfile.mkstemp(
            prefix=f".{source_hash}.",
            suffix=".tmp",
            dir=target.parent,
        )
        try:
            with os.fdopen(fd, "wb") as temp_file:
                temp_file.write(data)
            os.replace(temp_name, target)
        except Exception:
            Path(temp_name).unlink(missing_ok=True)
            raise
        return StoredEvidence(storage_path=str(relative_path), created=True)

    def path_for(self, storage_path: str) -> Path:
        relative = PurePosixPath(storage_path)
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError("Unsafe evidence storage path.")
        resolved = (self.root / Path(*relative.parts)).resolve()
        root = self.root.resolve()
        if root != resolved and root not in resolved.parents:
            raise ValueError("Evidence storage path escapes storage root.")
        return resolved

    def delete(self, storage_path: str) -> None:
        try:
            self.path_for(storage_path).unlink(missing_ok=True)
        except ValueError:
            return


def get_evidence_storage() -> LocalEvidenceStorage:
    return LocalEvidenceStorage(root=get_settings().evidence_storage_root)
