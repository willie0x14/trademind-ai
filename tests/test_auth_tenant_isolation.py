from __future__ import annotations

import uuid
from collections.abc import AsyncIterator, Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from typing import Any

from fastapi.testclient import TestClient

from trademind.db.session import get_db
from trademind.main import app
from trademind.models.entities import CandidateCheck, CandidateTrade, Trade, TradeEmbedding, User
from trademind.models.enums import TradeDirection, TradeOutcome


class _ScalarResult:
    def __init__(self, rows: list[Any]) -> None:
        self._rows = rows

    def all(self) -> list[Any]:
        return self._rows


class _FakeAsyncSession:
    def __init__(self) -> None:
        self.users: dict[uuid.UUID, User] = {}
        self.trades: list[Trade] = []
        self.trade_embeddings: list[TradeEmbedding] = []
        self.candidate_trades: list[CandidateTrade] = []
        self.candidate_checks: list[CandidateCheck] = []

    def add_user(self, *, user_id: uuid.UUID, email: str) -> User:
        user = User(id=user_id, email=email, display_name=email.split("@")[0])
        self._assign_persisted_defaults(user)
        self.users[user_id] = user
        return user

    def add(self, entity: Any) -> None:
        self._assign_persisted_defaults(entity)
        if isinstance(entity, Trade):
            self.trades.append(entity)
        elif isinstance(entity, TradeEmbedding):
            self.trade_embeddings.append(entity)
        elif isinstance(entity, CandidateTrade):
            self.candidate_trades.append(entity)
        elif isinstance(entity, CandidateCheck):
            self.candidate_checks.append(entity)
        elif isinstance(entity, User):
            self.users[entity.id] = entity

    async def flush(self) -> None:
        return None

    async def commit(self) -> None:
        return None

    async def refresh(self, _entity: Any) -> None:
        return None

    async def scalar(self, statement: Any) -> Any:
        entity = self._selected_entity(statement)
        params = self._statement_params(statement)
        if entity is User:
            user_id = self._first_uuid(params)
            return self.users.get(user_id)
        if entity is Trade:
            trade_id, user_id = self._uuid_pair(params)
            return next(
                (
                    trade
                    for trade in self.trades
                    if trade.id == trade_id and trade.user_id == user_id
                ),
                None,
            )
        raise AssertionError(f"Unsupported scalar statement entity: {entity}")

    async def scalars(self, statement: Any) -> _ScalarResult:
        entity = self._selected_entity(statement)
        if entity is not Trade:
            raise AssertionError(f"Unsupported scalars statement entity: {entity}")
        user_id = self._first_uuid(self._statement_params(statement))
        rows = [trade for trade in self.trades if trade.user_id == user_id]
        rows.sort(key=lambda trade: trade.created_at, reverse=True)
        return _ScalarResult(rows)

    async def execute(self, statement: Any) -> _ScalarResult:
        params = self._statement_params(statement)
        user_id = self._first_uuid(params)
        direction = next(
            value for value in params.values() if isinstance(value, TradeDirection)
        )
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

    def _first_uuid(self, params: dict[str, Any]) -> uuid.UUID:
        return next(value for value in params.values() if isinstance(value, uuid.UUID))

    def _uuid_pair(self, params: dict[str, Any]) -> tuple[uuid.UUID, uuid.UUID]:
        values = [value for value in params.values() if isinstance(value, uuid.UUID)]
        return values[0], values[1]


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


def _trade_payload(*, outcome: str = "win", result_r: float = 2.0) -> dict[str, Any]:
    return {
        "asset": "BTCUSDT",
        "direction": "long",
        "timeframe": "15m",
        "strategy": "ICT",
        "setup_tags": ["liquidity_sweep", "mss", "fvg"],
        "mistake_tags": [],
        "result_r": result_r,
        "outcome": outcome,
        "thesis": "4H bullish bias, sweep then displacement.",
        "review": "Waited for confirmation.",
        "market_context": {"htf_bias": "bullish"},
    }


def _candidate_payload() -> dict[str, Any]:
    return {
        "asset": "BTCUSDT",
        "direction": "long",
        "timeframe": "15m",
        "strategy": "ICT",
        "setup_tags": ["liquidity_sweep", "fvg", "displacement"],
        "thesis": "4H bullish bias. Sell-side liquidity was swept.",
        "observed_signals": {"htf_bias": "bullish", "liquidity_sweep": True},
        "top_k": 20,
    }


def test_trade_create_and_list_use_authenticated_owner() -> None:
    session = _FakeAsyncSession()
    user_a_id = uuid.uuid4()
    user_b_id = uuid.uuid4()
    session.add_user(user_id=user_a_id, email="a@example.com")
    session.add_user(user_id=user_b_id, email="b@example.com")

    with _client_with_session(session) as client:
        response_a = client.post(
            "/api/v1/trades",
            headers={"X-User-Id": str(user_a_id)},
            json=_trade_payload(outcome="win", result_r=2.1),
        )
        response_b = client.post(
            "/api/v1/trades",
            headers={"X-User-Id": str(user_b_id)},
            json=_trade_payload(outcome="loss", result_r=-1.0),
        )
        list_a = client.get("/api/v1/trades", headers={"X-User-Id": str(user_a_id)})
        list_b = client.get("/api/v1/trades", headers={"X-User-Id": str(user_b_id)})

    assert response_a.status_code == 201
    assert response_b.status_code == 201
    assert response_a.json()["user_id"] == str(user_a_id)
    assert response_b.json()["user_id"] == str(user_b_id)
    assert {trade.user_id for trade in session.trades} == {user_a_id, user_b_id}
    assert [trade["user_id"] for trade in list_a.json()] == [str(user_a_id)]
    assert [trade["user_id"] for trade in list_b.json()] == [str(user_b_id)]


def test_cross_tenant_trade_read_returns_not_found() -> None:
    session = _FakeAsyncSession()
    user_a_id = uuid.uuid4()
    user_b_id = uuid.uuid4()
    session.add_user(user_id=user_a_id, email="a@example.com")
    session.add_user(user_id=user_b_id, email="b@example.com")

    with _client_with_session(session) as client:
        created = client.post(
            "/api/v1/trades",
            headers={"X-User-Id": str(user_a_id)},
            json=_trade_payload(),
        )
        trade_id = created.json()["id"]
        owner_read = client.get(
            f"/api/v1/trades/{trade_id}", headers={"X-User-Id": str(user_a_id)}
        )
        cross_read = client.get(
            f"/api/v1/trades/{trade_id}", headers={"X-User-Id": str(user_b_id)}
        )

    assert owner_read.status_code == 200
    assert cross_read.status_code == 404


def test_request_body_user_id_is_rejected() -> None:
    session = _FakeAsyncSession()
    user_a_id = uuid.uuid4()
    user_b_id = uuid.uuid4()
    session.add_user(user_id=user_a_id, email="a@example.com")
    session.add_user(user_id=user_b_id, email="b@example.com")

    trade_payload = _trade_payload()
    trade_payload["user_id"] = str(user_b_id)
    candidate_payload = _candidate_payload()
    candidate_payload["user_id"] = str(user_b_id)

    with _client_with_session(session) as client:
        trade_response = client.post(
            "/api/v1/trades",
            headers={"X-User-Id": str(user_a_id)},
            json=trade_payload,
        )
        candidate_response = client.post(
            "/api/v1/candidate-checks/evaluate",
            headers={"X-User-Id": str(user_a_id)},
            json=candidate_payload,
        )

    assert trade_response.status_code == 422
    assert candidate_response.status_code == 422


def test_candidate_check_statistics_are_isolated_by_authenticated_user() -> None:
    session = _FakeAsyncSession()
    user_a_id = uuid.uuid4()
    user_b_id = uuid.uuid4()
    session.add_user(user_id=user_a_id, email="a@example.com")
    session.add_user(user_id=user_b_id, email="b@example.com")

    with _client_with_session(session) as client:
        for _ in range(10):
            client.post(
                "/api/v1/trades",
                headers={"X-User-Id": str(user_a_id)},
                json=_trade_payload(outcome="win", result_r=2.0),
            )
            client.post(
                "/api/v1/trades",
                headers={"X-User-Id": str(user_b_id)},
                json=_trade_payload(outcome="loss", result_r=-1.0),
            )

        check_a = client.post(
            "/api/v1/candidate-checks/evaluate",
            headers={"X-User-Id": str(user_a_id)},
            json=_candidate_payload(),
        )
        check_b = client.post(
            "/api/v1/candidate-checks/evaluate",
            headers={"X-User-Id": str(user_b_id)},
            json=_candidate_payload(),
        )

    body_a = check_a.json()
    body_b = check_b.json()
    assert check_a.status_code == 200
    assert check_b.status_code == 200
    assert body_a["sample_size"] == 10
    assert body_b["sample_size"] == 10
    assert body_a["raw_win_rate"] == 1.0
    assert body_b["raw_win_rate"] == 0.0
    assert body_a["estimated_win_rate"] > 0.9
    assert body_b["estimated_win_rate"] < 0.1
    assert {check.user_id for check in session.candidate_checks} == {user_a_id, user_b_id}
    b_trade_ids = {str(trade.id) for trade in session.trades if trade.user_id == user_b_id}
    assert {match["trade_id"] for match in body_b["matched_trades"]} == b_trade_ids


def test_auth_header_is_required_and_validated() -> None:
    session = _FakeAsyncSession()
    session.add_user(user_id=uuid.uuid4(), email="a@example.com")

    with _client_with_session(session) as client:
        missing = client.get("/api/v1/trades")
        malformed = client.get("/api/v1/trades", headers={"X-User-Id": "not-a-uuid"})
        nonexistent = client.get("/api/v1/trades", headers={"X-User-Id": str(uuid.uuid4())})

    assert missing.status_code == 401
    assert malformed.status_code == 401
    assert nonexistent.status_code == 401
