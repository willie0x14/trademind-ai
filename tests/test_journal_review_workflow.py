from __future__ import annotations

import uuid
from collections.abc import AsyncIterator, Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from typing import Any

from fastapi.testclient import TestClient

from trademind.db.session import get_db
from trademind.main import app
from trademind.models.entities import (
    CandidateCheck,
    CandidateTrade,
    JournalRecord,
    Trade,
    TradeEmbedding,
    User,
)
from trademind.models.enums import JournalReviewStatus, SourceType, TradeDirection, TradeOutcome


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
        self.journal_records: list[JournalRecord] = []
        self.trades: list[Trade] = []
        self.trade_embeddings: list[TradeEmbedding] = []
        self.candidate_trades: list[CandidateTrade] = []
        self.candidate_checks: list[CandidateCheck] = []
        self.commit_count = 0
        self.rollback_count = 0

    def add_user(self, *, user_id: uuid.UUID, email: str) -> User:
        user = User(id=user_id, email=email, display_name=email.split("@")[0])
        self._assign_persisted_defaults(user)
        self.users[user_id] = user
        return user

    def add_journal_record(
        self,
        *,
        user_id: uuid.UUID,
        raw_fields: dict[str, Any],
        review_status: JournalReviewStatus = JournalReviewStatus.PENDING,
        source_path: str = "Exports/EURUSD_2026-07-24.csv#row=1",
        import_session_id: uuid.UUID | None = None,
    ) -> JournalRecord:
        record = JournalRecord(
            user_id=user_id,
            import_session_id=import_session_id,
            source_type=SourceType.NOTION_ZIP,
            source_ref=source_path,
            source_path=source_path,
            source_record_key="row=1",
            title="Imported row",
            raw_text="raw text",
            raw_fields=raw_fields,
            normalized_text=None,
            source_metadata={"content_type": "csv_row"},
            source_hash=uuid.uuid4().hex,
            review_status=review_status,
        )
        self.add(record)
        return record

    def add(self, entity: Any) -> None:
        self._assign_persisted_defaults(entity)
        if isinstance(entity, User):
            self.users[entity.id] = entity
        elif isinstance(entity, JournalRecord):
            self.journal_records.append(entity)
        elif isinstance(entity, Trade):
            self.trades.append(entity)
        elif isinstance(entity, TradeEmbedding):
            self.trade_embeddings.append(entity)
        elif isinstance(entity, CandidateTrade):
            self.candidate_trades.append(entity)
        elif isinstance(entity, CandidateCheck):
            self.candidate_checks.append(entity)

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
        uuids = [value for value in params.values() if isinstance(value, uuid.UUID)]
        if entity is User:
            return self.users.get(uuids[0])
        if entity is JournalRecord:
            record_id, user_id = uuids[0], uuids[1]
            return next(
                (
                    record
                    for record in self.journal_records
                    if record.id == record_id and record.user_id == user_id
                ),
                None,
            )
        if entity is Trade:
            user_id = uuids[-1]
            if len(uuids) >= 2:
                lookup_id = uuids[0]
                return next(
                    (
                        trade
                        for trade in self.trades
                        if trade.user_id == user_id
                        and (trade.id == lookup_id or trade.journal_record_id == lookup_id)
                    ),
                    None,
                )
        raise AssertionError(f"Unsupported scalar statement entity: {entity}")

    async def scalars(self, statement: Any) -> _ScalarResult:
        entity = self._selected_entity(statement)
        params = self._statement_params(statement)
        uuids = [value for value in params.values() if isinstance(value, uuid.UUID)]
        if entity is JournalRecord:
            user_id = uuids[0]
            rows = [record for record in self.journal_records if record.user_id == user_id]
            if len(uuids) > 1:
                import_session_id = uuids[1]
                rows = [record for record in rows if record.import_session_id == import_session_id]
            statuses = [
                value for value in params.values() if isinstance(value, JournalReviewStatus)
            ]
            if statuses:
                rows = [record for record in rows if record.review_status == statuses[0]]
            rows.sort(key=lambda record: record.created_at, reverse=True)
            integers = [value for value in params.values() if isinstance(value, int)]
            if integers:
                limit = integers[0]
                offset = integers[1] if len(integers) > 1 else 0
                rows = rows[offset : offset + limit]
            return _ScalarResult(rows)
        if entity is Trade:
            user_id = uuids[0]
            rows = [trade for trade in self.trades if trade.user_id == user_id]
            rows.sort(key=lambda trade: trade.created_at, reverse=True)
            return _ScalarResult(rows)
        raise AssertionError(f"Unsupported scalars statement entity: {entity}")

    async def execute(self, statement: Any) -> _ScalarResult:
        selected_entity = self._selected_entity(statement)
        if selected_entity is None:
            params = self._statement_params(statement)
            uuids = [value for value in params.values() if isinstance(value, uuid.UUID)]
            user_id = uuids[0]
            rows = [record for record in self.journal_records if record.user_id == user_id]
            if len(uuids) > 1:
                import_session_id = uuids[1]
                rows = [record for record in rows if record.import_session_id == import_session_id]
            statuses = [
                value for value in params.values() if isinstance(value, JournalReviewStatus)
            ]
            if statuses:
                rows = [record for record in rows if record.review_status == statuses[0]]
            return _SingleScalarResult(len(rows))

        params = self._statement_params(statement)
        user_id = next(value for value in params.values() if isinstance(value, uuid.UUID))
        direction = next(value for value in params.values() if isinstance(value, TradeDirection))
        embedded_trade_ids = {embedding.trade_id for embedding in self.trade_embeddings}
        rows = [
            (trade, 0.0)
            for trade in self.trades
            if trade.user_id == user_id
            and trade.direction == direction
            and trade.outcome != TradeOutcome.OPEN
            and trade.id in embedded_trade_ids
        ]
        return _ScalarResult(rows)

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


def _raw_fields(**overrides: str) -> dict[str, str]:
    fields = {
        "DIRECTION": "SHORT",
        "TIME ZONE": "15M",
        "Outcome": "Clean Loss",
        "RESULT": "No",
        "RR": "-1",
        "ENTRY REASON": "A clear entry rationale.",
        "REVIEW": "A concise review.",
        "SETUP TYPE": "Breakdown, Range Reversal",
        "ENTRY PRICE": "1.13725",
        "STOP LOSS": "1.13785",
        "TARGET PRICE": "1.13415",
        "HTF Bias": "Bearish",
    }
    fields.update(overrides)
    return fields


def _candidate_payload() -> dict[str, Any]:
    return {
        "asset": "EURUSD",
        "direction": "short",
        "timeframe": "15m",
        "strategy": "ICT",
        "setup_tags": ["Breakdown"],
        "thesis": "A clear entry rationale.",
        "observed_signals": {"htf_bias": "Bearish"},
        "top_k": 20,
    }


def test_normalize_pending_journal_record_returns_conservative_draft() -> None:
    session = _FakeAsyncSession()
    user_id = uuid.uuid4()
    session.add_user(user_id=user_id, email="owner@example.com")
    record = session.add_journal_record(user_id=user_id, raw_fields=_raw_fields())

    with _client_with_session(session) as client:
        response = client.post(
            f"/api/v1/journal-records/{record.id}/normalize",
            headers={"X-User-Id": str(user_id)},
        )

    body = response.json()
    assert response.status_code == 200
    assert body["source_journal_record_id"] == str(record.id)
    assert body["asset"] == "EURUSD"
    assert body["direction"] == "short"
    assert body["timeframe"] == "15m"
    assert body["outcome"] == "loss"
    assert body["result_r"] == -1.0
    assert body["strategy"] is None
    assert body["setup_tags"] == ["Breakdown", "Range Reversal"]
    assert body["missing_required_fields"] == []
    assert record.normalized_data is not None
    assert record.normalized_at is not None
    assert record.review_status == JournalReviewStatus.PENDING


def test_review_queue_filters_pending_records_for_current_user() -> None:
    session = _FakeAsyncSession()
    owner_id = uuid.uuid4()
    other_id = uuid.uuid4()
    session.add_user(user_id=owner_id, email="owner@example.com")
    session.add_user(user_id=other_id, email="other@example.com")
    owner_pending = session.add_journal_record(user_id=owner_id, raw_fields=_raw_fields())
    session.add_journal_record(
        user_id=owner_id,
        raw_fields=_raw_fields(),
        review_status=JournalReviewStatus.REVIEWED,
    )
    session.add_journal_record(user_id=other_id, raw_fields=_raw_fields())

    with _client_with_session(session) as client:
        response = client.get(
            "/api/v1/journal-records",
            headers={"X-User-Id": str(owner_id)},
            params={"review_status": "pending", "limit": 20, "offset": 0},
        )

    body = response.json()
    assert response.status_code == 200
    assert body["total"] == 1
    assert body["limit"] == 20
    assert body["offset"] == 0
    assert [item["id"] for item in body["items"]] == [str(owner_pending.id)]
    assert "raw_text" not in body["items"][0]
    assert "raw_fields" not in body["items"][0]


def test_review_queue_filters_by_import_id() -> None:
    session = _FakeAsyncSession()
    user_id = uuid.uuid4()
    import_a_id = uuid.uuid4()
    import_b_id = uuid.uuid4()
    session.add_user(user_id=user_id, email="owner@example.com")
    record_a = session.add_journal_record(
        user_id=user_id,
        raw_fields=_raw_fields(),
        import_session_id=import_a_id,
    )
    session.add_journal_record(
        user_id=user_id,
        raw_fields=_raw_fields(),
        import_session_id=import_b_id,
    )

    with _client_with_session(session) as client:
        response = client.get(
            "/api/v1/journal-records",
            headers={"X-User-Id": str(user_id)},
            params={"import_id": str(import_a_id), "review_status": "pending"},
        )

    assert response.status_code == 200
    assert response.json()["total"] == 1
    assert response.json()["items"][0]["id"] == str(record_a.id)


def test_review_queue_paginates_with_limit_and_offset() -> None:
    session = _FakeAsyncSession()
    user_id = uuid.uuid4()
    session.add_user(user_id=user_id, email="owner@example.com")
    first = session.add_journal_record(user_id=user_id, raw_fields=_raw_fields())
    second = session.add_journal_record(user_id=user_id, raw_fields=_raw_fields())
    third = session.add_journal_record(user_id=user_id, raw_fields=_raw_fields())
    first.created_at = datetime(2026, 1, 1, tzinfo=UTC)
    second.created_at = datetime(2026, 1, 2, tzinfo=UTC)
    third.created_at = datetime(2026, 1, 3, tzinfo=UTC)

    with _client_with_session(session) as client:
        response = client.get(
            "/api/v1/journal-records",
            headers={"X-User-Id": str(user_id)},
            params={"limit": 1, "offset": 1},
        )

    body = response.json()
    assert response.status_code == 200
    assert body["total"] == 3
    assert body["limit"] == 1
    assert body["offset"] == 1
    assert [item["id"] for item in body["items"]] == [str(second.id)]


def test_get_single_record_returns_owned_detail() -> None:
    session = _FakeAsyncSession()
    user_id = uuid.uuid4()
    session.add_user(user_id=user_id, email="owner@example.com")
    record = session.add_journal_record(user_id=user_id, raw_fields=_raw_fields())
    record.normalized_data = {"asset": "EURUSD", "strategy": "ICT"}
    record.normalization_warnings = ["strategy missing; user supplied later."]

    with _client_with_session(session) as client:
        response = client.get(
            f"/api/v1/journal-records/{record.id}",
            headers={"X-User-Id": str(user_id)},
        )

    body = response.json()
    assert response.status_code == 200
    assert body["id"] == str(record.id)
    assert body["raw_text"] == "raw text"
    assert body["raw_fields"]["DIRECTION"] == "SHORT"
    assert body["normalized_data"]["strategy"] == "ICT"
    assert body["normalization_warnings"] == ["strategy missing; user supplied later."]


def test_cross_tenant_detail_returns_404() -> None:
    session = _FakeAsyncSession()
    owner_id = uuid.uuid4()
    other_id = uuid.uuid4()
    session.add_user(user_id=owner_id, email="owner@example.com")
    session.add_user(user_id=other_id, email="other@example.com")
    record = session.add_journal_record(user_id=owner_id, raw_fields=_raw_fields())

    with _client_with_session(session) as client:
        response = client.get(
            f"/api/v1/journal-records/{record.id}",
            headers={"X-User-Id": str(other_id)},
        )

    assert response.status_code == 404


def test_second_normalize_returns_existing_draft_without_overwriting_manual_edits() -> None:
    session = _FakeAsyncSession()
    user_id = uuid.uuid4()
    session.add_user(user_id=user_id, email="owner@example.com")
    record = session.add_journal_record(user_id=user_id, raw_fields=_raw_fields())

    with _client_with_session(session) as client:
        first = client.post(
            f"/api/v1/journal-records/{record.id}/normalize",
            headers={"X-User-Id": str(user_id)},
        )
        patch = client.patch(
            f"/api/v1/journal-records/{record.id}/draft",
            headers={"X-User-Id": str(user_id)},
            json={"strategy": "ICT", "timeframe": "5m"},
        )
        second = client.post(
            f"/api/v1/journal-records/{record.id}/normalize",
            headers={"X-User-Id": str(user_id)},
        )

    assert first.status_code == 200
    assert patch.status_code == 200
    assert second.status_code == 200
    assert second.json()["strategy"] == "ICT"
    assert second.json()["timeframe"] == "5m"
    assert record.normalized_data["strategy"] == "ICT"
    assert record.normalized_data["timeframe"] == "5m"


def test_patch_draft_partial_update_preserves_other_fields() -> None:
    session = _FakeAsyncSession()
    user_id = uuid.uuid4()
    session.add_user(user_id=user_id, email="owner@example.com")
    record = session.add_journal_record(user_id=user_id, raw_fields=_raw_fields())

    with _client_with_session(session) as client:
        normalize = client.post(
            f"/api/v1/journal-records/{record.id}/normalize",
            headers={"X-User-Id": str(user_id)},
        )
        patch = client.patch(
            f"/api/v1/journal-records/{record.id}/draft",
            headers={"X-User-Id": str(user_id)},
            json={"strategy": "ICT", "setup_tags": ["liquidity_sweep", "mss"]},
        )

    body = patch.json()
    assert normalize.status_code == 200
    assert patch.status_code == 200
    assert body["strategy"] == "ICT"
    assert body["setup_tags"] == ["liquidity_sweep", "mss"]
    assert body["asset"] == "EURUSD"
    assert body["direction"] == "short"
    assert body["mistake_tags"] == []
    assert record.normalization_warnings == body["normalization_warnings"]


def test_patch_draft_rejects_unknown_fields_and_user_id() -> None:
    session = _FakeAsyncSession()
    user_id = uuid.uuid4()
    session.add_user(user_id=user_id, email="owner@example.com")
    record = session.add_journal_record(user_id=user_id, raw_fields=_raw_fields())

    with _client_with_session(session) as client:
        unknown = client.patch(
            f"/api/v1/journal-records/{record.id}/draft",
            headers={"X-User-Id": str(user_id)},
            json={"not_a_trade_field": "x"},
        )
        user_id_attempt = client.patch(
            f"/api/v1/journal-records/{record.id}/draft",
            headers={"X-User-Id": str(user_id)},
            json={"user_id": str(uuid.uuid4())},
        )

    assert unknown.status_code == 422
    assert user_id_attempt.status_code == 422


def test_incomplete_draft_can_be_saved_but_not_approved() -> None:
    session = _FakeAsyncSession()
    user_id = uuid.uuid4()
    session.add_user(user_id=user_id, email="owner@example.com")
    record = session.add_journal_record(
        user_id=user_id,
        raw_fields=_raw_fields(DIRECTION="", Outcome="", RESULT=""),
        source_path="Exports/no-symbol.csv#row=1",
    )

    with _client_with_session(session) as client:
        patch = client.patch(
            f"/api/v1/journal-records/{record.id}/draft",
            headers={"X-User-Id": str(user_id)},
            json={"strategy": "ICT", "thesis": "Will complete fields later."},
        )
        approve = client.post(
            f"/api/v1/journal-records/{record.id}/approve",
            headers={"X-User-Id": str(user_id)},
            json={"overrides": {}},
        )

    assert patch.status_code == 200
    assert patch.json()["strategy"] == "ICT"
    assert approve.status_code == 422
    assert set(approve.json()["detail"]["missing_required_fields"]) == {
        "asset",
        "direction",
        "outcome",
    }
    assert session.trades == []


def test_normalize_unknown_values_warns_without_crashing() -> None:
    session = _FakeAsyncSession()
    user_id = uuid.uuid4()
    session.add_user(user_id=user_id, email="owner@example.com")
    record = session.add_journal_record(
        user_id=user_id,
        raw_fields=_raw_fields(DIRECTION="SIDEWAYS", Outcome="", RESULT="", RR="not-a-number"),
        source_path="Exports/no-symbol.csv#row=1",
    )

    with _client_with_session(session) as client:
        response = client.post(
            f"/api/v1/journal-records/{record.id}/normalize",
            headers={"X-User-Id": str(user_id)},
        )

    body = response.json()
    assert response.status_code == 200
    assert body["direction"] is None
    assert body["outcome"] is None
    assert body["result_r"] is None
    assert "direction" in body["missing_required_fields"]
    assert "outcome" in body["missing_required_fields"]
    assert body["normalization_warnings"]


def test_approve_valid_draft_creates_trade_embedding_and_reviews_record() -> None:
    session = _FakeAsyncSession()
    user_id = uuid.uuid4()
    session.add_user(user_id=user_id, email="owner@example.com")
    record = session.add_journal_record(user_id=user_id, raw_fields=_raw_fields())

    with _client_with_session(session) as client:
        response = client.post(
            f"/api/v1/journal-records/{record.id}/approve",
            headers={"X-User-Id": str(user_id)},
            json={"overrides": {"strategy": "ICT"}},
        )

    body = response.json()
    assert response.status_code == 201
    assert body["idempotent"] is False
    assert body["review_status"] == "reviewed"
    assert len(session.trades) == 1
    assert len(session.trade_embeddings) == 1
    assert session.trades[0].user_id == user_id
    assert session.trades[0].journal_record_id == record.id
    assert record.review_status == JournalReviewStatus.REVIEWED
    assert record.normalized_data is not None


def test_saved_draft_approve_creates_trade_from_persisted_values() -> None:
    session = _FakeAsyncSession()
    user_id = uuid.uuid4()
    session.add_user(user_id=user_id, email="owner@example.com")
    record = session.add_journal_record(user_id=user_id, raw_fields=_raw_fields())

    with _client_with_session(session) as client:
        normalize = client.post(
            f"/api/v1/journal-records/{record.id}/normalize",
            headers={"X-User-Id": str(user_id)},
        )
        patch = client.patch(
            f"/api/v1/journal-records/{record.id}/draft",
            headers={"X-User-Id": str(user_id)},
            json={
                "asset": "gbpusd",
                "direction": "long",
                "timeframe": "5m",
                "strategy": "ICT",
                "setup_tags": ["liquidity_sweep", "mss"],
                "mistake_tags": ["early_entry"],
                "result_r": 1.5,
                "outcome": "win",
                "thesis": "Edited thesis.",
                "review": "Edited review.",
                "market_context": {"session": "London"},
            },
        )
        approve = client.post(
            f"/api/v1/journal-records/{record.id}/approve",
            headers={"X-User-Id": str(user_id)},
            json={"overrides": {}},
        )

    trade = session.trades[0]
    assert normalize.status_code == 200
    assert patch.status_code == 200
    assert approve.status_code == 201
    assert trade.asset == "GBPUSD"
    assert trade.direction == TradeDirection.LONG
    assert trade.timeframe == "5m"
    assert trade.strategy == "ICT"
    assert trade.setup_tags == ["liquidity_sweep", "mss"]
    assert trade.mistake_tags == ["early_entry"]
    assert trade.result_r == 1.5
    assert trade.outcome == TradeOutcome.WIN
    assert trade.thesis == "Edited thesis."
    assert trade.review == "Edited review."
    assert trade.market_context == {"htf_bias": "Bearish", "session": "London"}
    assert len(session.trade_embeddings) == 1
    assert record.review_status == JournalReviewStatus.REVIEWED


def test_final_approve_overrides_can_override_persisted_draft() -> None:
    session = _FakeAsyncSession()
    user_id = uuid.uuid4()
    session.add_user(user_id=user_id, email="owner@example.com")
    record = session.add_journal_record(user_id=user_id, raw_fields=_raw_fields())

    with _client_with_session(session) as client:
        client.post(
            f"/api/v1/journal-records/{record.id}/normalize",
            headers={"X-User-Id": str(user_id)},
        )
        client.patch(
            f"/api/v1/journal-records/{record.id}/draft",
            headers={"X-User-Id": str(user_id)},
            json={"strategy": "ICT", "market_context": {"session": "London"}},
        )
        approve = client.post(
            f"/api/v1/journal-records/{record.id}/approve",
            headers={"X-User-Id": str(user_id)},
            json={
                "overrides": {
                    "strategy": "SMC",
                    "setup_tags": ["breakout"],
                    "market_context": {"volatility": "high"},
                }
            },
        )

    trade = session.trades[0]
    assert approve.status_code == 201
    assert trade.strategy == "SMC"
    assert trade.setup_tags == ["breakout"]
    assert trade.market_context == {
        "htf_bias": "Bearish",
        "session": "London",
        "volatility": "high",
    }


def test_approve_same_journal_record_twice_is_idempotent() -> None:
    session = _FakeAsyncSession()
    user_id = uuid.uuid4()
    session.add_user(user_id=user_id, email="owner@example.com")
    record = session.add_journal_record(user_id=user_id, raw_fields=_raw_fields())

    with _client_with_session(session) as client:
        first = client.post(
            f"/api/v1/journal-records/{record.id}/approve",
            headers={"X-User-Id": str(user_id)},
            json={"overrides": {"strategy": "ICT"}},
        )
        second = client.post(
            f"/api/v1/journal-records/{record.id}/approve",
            headers={"X-User-Id": str(user_id)},
            json={"overrides": {"strategy": "Other"}},
        )

    assert first.status_code == 201
    assert second.status_code == 200
    assert first.json()["trade"]["id"] == second.json()["trade"]["id"]
    assert second.json()["idempotent"] is True
    assert len(session.trades) == 1
    assert len(session.trade_embeddings) == 1


def test_approve_missing_required_fields_returns_422() -> None:
    session = _FakeAsyncSession()
    user_id = uuid.uuid4()
    session.add_user(user_id=user_id, email="owner@example.com")
    record = session.add_journal_record(
        user_id=user_id,
        raw_fields=_raw_fields(DIRECTION="", Outcome="", RESULT=""),
        source_path="Exports/no-symbol.csv#row=1",
    )

    with _client_with_session(session) as client:
        response = client.post(
            f"/api/v1/journal-records/{record.id}/approve",
            headers={"X-User-Id": str(user_id)},
            json={"overrides": {}},
        )

    assert response.status_code == 422
    assert set(response.json()["detail"]["missing_required_fields"]) == {
        "asset",
        "direction",
        "outcome",
    }
    assert session.trades == []
    assert session.trade_embeddings == []
    assert record.review_status == JournalReviewStatus.PENDING


def test_ignore_pending_record_marks_ignored_without_trade() -> None:
    session = _FakeAsyncSession()
    user_id = uuid.uuid4()
    session.add_user(user_id=user_id, email="owner@example.com")
    record = session.add_journal_record(user_id=user_id, raw_fields=_raw_fields())

    with _client_with_session(session) as client:
        response = client.post(
            f"/api/v1/journal-records/{record.id}/ignore",
            headers={"X-User-Id": str(user_id)},
        )

    assert response.status_code == 200
    assert response.json()["review_status"] == "ignored"
    assert record.review_status == JournalReviewStatus.IGNORED
    assert session.trades == []
    assert session.trade_embeddings == []


def test_reviewed_and_ignored_records_cannot_patch_draft() -> None:
    session = _FakeAsyncSession()
    user_id = uuid.uuid4()
    session.add_user(user_id=user_id, email="owner@example.com")
    reviewed = session.add_journal_record(
        user_id=user_id,
        raw_fields=_raw_fields(),
        review_status=JournalReviewStatus.REVIEWED,
    )
    ignored = session.add_journal_record(
        user_id=user_id,
        raw_fields=_raw_fields(),
        review_status=JournalReviewStatus.IGNORED,
    )

    with _client_with_session(session) as client:
        reviewed_response = client.patch(
            f"/api/v1/journal-records/{reviewed.id}/draft",
            headers={"X-User-Id": str(user_id)},
            json={"strategy": "ICT"},
        )
        ignored_response = client.patch(
            f"/api/v1/journal-records/{ignored.id}/draft",
            headers={"X-User-Id": str(user_id)},
            json={"strategy": "ICT"},
        )

    assert reviewed_response.status_code == 409
    assert ignored_response.status_code == 409


def test_cross_tenant_user_cannot_review_other_users_record() -> None:
    session = _FakeAsyncSession()
    owner_id = uuid.uuid4()
    other_id = uuid.uuid4()
    session.add_user(user_id=owner_id, email="owner@example.com")
    session.add_user(user_id=other_id, email="other@example.com")
    record = session.add_journal_record(user_id=owner_id, raw_fields=_raw_fields())

    with _client_with_session(session) as client:
        normalize = client.post(
            f"/api/v1/journal-records/{record.id}/normalize",
            headers={"X-User-Id": str(other_id)},
        )
        approve = client.post(
            f"/api/v1/journal-records/{record.id}/approve",
            headers={"X-User-Id": str(other_id)},
            json={"overrides": {"strategy": "ICT"}},
        )
        ignore = client.post(
            f"/api/v1/journal-records/{record.id}/ignore",
            headers={"X-User-Id": str(other_id)},
        )
        patch = client.patch(
            f"/api/v1/journal-records/{record.id}/draft",
            headers={"X-User-Id": str(other_id)},
            json={"strategy": "ICT"},
        )

    assert normalize.status_code == 404
    assert approve.status_code == 404
    assert ignore.status_code == 404
    assert patch.status_code == 404
    assert session.trades == []
    assert record.review_status == JournalReviewStatus.PENDING


def test_approved_imported_trade_is_eligible_for_candidate_retrieval() -> None:
    session = _FakeAsyncSession()
    user_id = uuid.uuid4()
    session.add_user(user_id=user_id, email="owner@example.com")
    record = session.add_journal_record(user_id=user_id, raw_fields=_raw_fields())

    with _client_with_session(session) as client:
        approve = client.post(
            f"/api/v1/journal-records/{record.id}/approve",
            headers={"X-User-Id": str(user_id)},
            json={"overrides": {"strategy": "ICT"}},
        )
        candidate = client.post(
            "/api/v1/candidate-checks/evaluate",
            headers={"X-User-Id": str(user_id)},
            json=_candidate_payload(),
        )

    assert approve.status_code == 201
    assert candidate.status_code == 200
    assert candidate.json()["sample_size"] == 1
    assert candidate.json()["matched_trades"][0]["trade_id"] == approve.json()["trade"]["id"]
