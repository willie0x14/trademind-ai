from __future__ import annotations

import io
import uuid
import zipfile
from collections.abc import AsyncIterator, Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from typing import Any

from fastapi.testclient import TestClient

from trademind.db.session import get_db
from trademind.main import app
from trademind.models.entities import ImportSession, JournalRecord, User


class _ScalarResult:
    def __init__(self, rows: list[Any]) -> None:
        self._rows = rows

    def all(self) -> list[Any]:
        return self._rows


class _SingleScalarResult:
    def __init__(self, value: Any) -> None:
        self._value = value

    def scalar_one(self) -> Any:
        return self._value


class _FakeAsyncSession:
    def __init__(self) -> None:
        self.users: dict[uuid.UUID, User] = {}
        self.import_sessions: list[ImportSession] = []
        self.journal_records: list[JournalRecord] = []
        self.rollback_count = 0
        self.commit_count = 0

    def add_user(self, *, user_id: uuid.UUID, email: str) -> User:
        user = User(id=user_id, email=email, display_name=email.split("@")[0])
        self._assign_persisted_defaults(user)
        self.users[user_id] = user
        return user

    def add(self, entity: Any) -> None:
        self._assign_persisted_defaults(entity)
        if isinstance(entity, ImportSession):
            self.import_sessions.append(entity)
        elif isinstance(entity, JournalRecord):
            self.journal_records.append(entity)
        elif isinstance(entity, User):
            self.users[entity.id] = entity

    async def flush(self) -> None:
        return None

    async def commit(self) -> None:
        self.commit_count += 1

    async def rollback(self) -> None:
        self.rollback_count += 1

    async def refresh(self, _entity: Any) -> None:
        return None

    async def scalar(self, statement: Any) -> Any:
        entity = self._selected_entity(statement)
        params = self._statement_params(statement)
        if entity is User:
            return self.users.get(self._first_uuid(params))
        if entity is ImportSession:
            values = list(params.values())
            uuid_values = [value for value in values if isinstance(value, uuid.UUID)]
            string_values = [value for value in values if isinstance(value, str)]
            if len(string_values) >= 2:
                user_id = uuid_values[0]
                source_hash = string_values[-1]
                return next(
                    (
                        session
                        for session in self.import_sessions
                        if session.user_id == user_id and session.source_hash == source_hash
                    ),
                    None,
                )
            import_id, user_id = uuid_values[0], uuid_values[1]
            return next(
                (
                    session
                    for session in self.import_sessions
                    if session.id == import_id and session.user_id == user_id
                ),
                None,
            )
        raise AssertionError(f"Unsupported scalar statement entity: {entity}")

    async def scalars(self, statement: Any) -> _ScalarResult:
        entity = self._selected_entity(statement)
        params = self._statement_params(statement)
        values = list(params.values())
        user_ids = [value for value in values if isinstance(value, uuid.UUID)]
        user_id = user_ids[0]
        if entity is ImportSession:
            rows = [session for session in self.import_sessions if session.user_id == user_id]
            rows.sort(key=lambda session: session.created_at, reverse=True)
            return _ScalarResult(rows)
        if entity is JournalRecord:
            rows = [record for record in self.journal_records if record.user_id == user_id]
            if len(user_ids) > 1:
                import_session_id = user_ids[1]
                rows = [record for record in rows if record.import_session_id == import_session_id]
            rows.sort(key=lambda record: record.created_at, reverse=True)
            return _ScalarResult(rows)
        raise AssertionError(f"Unsupported scalars statement entity: {entity}")

    async def execute(self, statement: Any) -> _SingleScalarResult:
        params = self._statement_params(statement)
        values = list(params.values())
        user_ids = [value for value in values if isinstance(value, uuid.UUID)]
        user_id = user_ids[0]
        rows = [record for record in self.journal_records if record.user_id == user_id]
        if len(user_ids) > 1:
            import_session_id = user_ids[1]
            rows = [record for record in rows if record.import_session_id == import_session_id]
        return _SingleScalarResult(len(rows))

    def _assign_persisted_defaults(self, entity: Any) -> None:
        if getattr(entity, "id", None) is None:
            entity.id = uuid.uuid4()
        now = datetime.now(UTC)
        if getattr(entity, "created_at", None) is None:
            entity.created_at = now
        if getattr(entity, "updated_at", None) is None:
            entity.updated_at = now

    def _selected_entity(self, statement: Any) -> Any:
        descriptions = getattr(statement, "column_descriptions", [])
        return descriptions[0].get("entity") if descriptions else None

    def _statement_params(self, statement: Any) -> dict[str, Any]:
        return dict(statement.compile().params)

    def _first_uuid(self, params: dict[str, Any]) -> uuid.UUID:
        return next(value for value in params.values() if isinstance(value, uuid.UUID))


@contextmanager
def _client_with_session(session: _FakeAsyncSession) -> Iterator[TestClient]:
    async def override_get_db() -> AsyncIterator[_FakeAsyncSession]:
        yield session

    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(app) as client:
            yield client
    finally:
        app.dependency_overrides.clear()


def _notion_zip(entries: dict[str, str]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for path, content in entries.items():
            archive.writestr(path, content)
    return buffer.getvalue()


def _upload_file(zip_bytes: bytes) -> dict[str, tuple[str, bytes, str]]:
    return {"file": ("notion-export.zip", zip_bytes, "application/zip")}


def test_authenticated_import_persists_session_and_pending_journal_records() -> None:
    session = _FakeAsyncSession()
    user_id = uuid.uuid4()
    session.add_user(user_id=user_id, email="owner@example.com")
    zip_bytes = _notion_zip(
        {
            "Trades/BTC.md": "# BTC long\nWaited for sweep.",
            "Trades/table.csv": (
                "Asset,Direction,Unknown Column\nETH,Short,kept\nSOL,Long,also kept\n"
            ),
        }
    )

    with _client_with_session(session) as client:
        response = client.post(
            "/api/v1/imports/notion",
            headers={"X-User-Id": str(user_id)},
            files=_upload_file(zip_bytes),
        )

    body = response.json()
    assert response.status_code == 201
    assert body["status"] == "completed"
    assert body["record_count"] == 3
    assert body["created_count"] == 3
    assert body["duplicate_count"] == 0
    assert body["idempotent"] is False
    assert len(session.import_sessions) == 1
    assert len(session.journal_records) == 3
    assert {record.user_id for record in session.journal_records} == {user_id}
    assert {record.review_status for record in session.journal_records} == {"pending"}
    assert any(
        record.raw_fields.get("Unknown Column") == "kept"
        for record in session.journal_records
    )


def test_same_zip_upload_is_idempotent_and_does_not_duplicate_records() -> None:
    session = _FakeAsyncSession()
    user_id = uuid.uuid4()
    session.add_user(user_id=user_id, email="owner@example.com")
    zip_bytes = _notion_zip({"Trades/table.csv": "Asset,Direction\nETH,Short\nSOL,Long\n"})

    with _client_with_session(session) as client:
        first = client.post(
            "/api/v1/imports/notion",
            headers={"X-User-Id": str(user_id)},
            files=_upload_file(zip_bytes),
        )
        second = client.post(
            "/api/v1/imports/notion",
            headers={"X-User-Id": str(user_id)},
            files=_upload_file(zip_bytes),
        )

    assert first.status_code == 201
    assert second.status_code == 200
    assert first.json()["import_id"] == second.json()["import_id"]
    assert second.json()["created_count"] == 0
    assert second.json()["duplicate_count"] == 2
    assert second.json()["idempotent"] is True
    assert len(session.import_sessions) == 1
    assert len(session.journal_records) == 2


def test_import_and_journal_record_reads_are_tenant_isolated() -> None:
    session = _FakeAsyncSession()
    owner_id = uuid.uuid4()
    other_id = uuid.uuid4()
    session.add_user(user_id=owner_id, email="owner@example.com")
    session.add_user(user_id=other_id, email="other@example.com")
    zip_bytes = _notion_zip({"Trades/BTC.md": "# BTC long\nWaited for sweep."})

    with _client_with_session(session) as client:
        created = client.post(
            "/api/v1/imports/notion",
            headers={"X-User-Id": str(owner_id)},
            files=_upload_file(zip_bytes),
        )
        import_id = created.json()["import_id"]
        owner_records = client.get(
            "/api/v1/journal-records",
            headers={"X-User-Id": str(owner_id)},
            params={"import_id": import_id},
        )
        other_records = client.get(
            "/api/v1/journal-records",
            headers={"X-User-Id": str(other_id)},
            params={"import_id": import_id},
        )
        other_import = client.get(
            f"/api/v1/imports/{import_id}",
            headers={"X-User-Id": str(other_id)},
        )

    assert created.status_code == 201
    assert owner_records.status_code == 200
    assert len(owner_records.json()["items"]) == 1
    assert other_records.status_code == 200
    assert other_records.json()["items"] == []
    assert other_records.json()["total"] == 0
    assert other_import.status_code == 404


def test_missing_auth_is_rejected_for_persistent_import() -> None:
    session = _FakeAsyncSession()
    zip_bytes = _notion_zip({"Trades/BTC.md": "# BTC long"})

    with _client_with_session(session) as client:
        response = client.post("/api/v1/imports/notion", files=_upload_file(zip_bytes))

    assert response.status_code == 401
    assert session.import_sessions == []
    assert session.journal_records == []


def test_invalid_zip_does_not_leave_completed_import_or_records() -> None:
    session = _FakeAsyncSession()
    user_id = uuid.uuid4()
    session.add_user(user_id=user_id, email="owner@example.com")

    with _client_with_session(session) as client:
        response = client.post(
            "/api/v1/imports/notion",
            headers={"X-User-Id": str(user_id)},
            files=_upload_file(b"not a zip"),
        )

    assert response.status_code == 400
    assert [import_session.status for import_session in session.import_sessions] == []
    assert session.journal_records == []
