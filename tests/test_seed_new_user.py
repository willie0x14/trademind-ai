from __future__ import annotations

import importlib.util
import uuid
from pathlib import Path
from typing import Any

from trademind.models.entities import User


def _load_seed_new_user_module() -> Any:
    module_path = Path(__file__).resolve().parents[1] / "scripts" / "seed_new_user.py"
    spec = importlib.util.spec_from_file_location("seed_new_user", module_path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class _FakeAsyncSession:
    def __init__(self) -> None:
        self.added: list[Any] = []
        self.commit_count = 0
        self.refresh_count = 0

    def add(self, entity: Any) -> None:
        self.added.append(entity)

    async def commit(self) -> None:
        self.commit_count += 1

    async def refresh(self, _entity: Any) -> None:
        self.refresh_count += 1


async def test_create_new_dev_user_uses_uuid4_value_without_seeding_trades() -> None:
    module = _load_seed_new_user_module()
    generated_id = uuid.UUID("11111111-1111-4111-8111-111111111111")
    session = _FakeAsyncSession()

    user = await module.create_new_dev_user(session, id_factory=lambda: generated_id)

    assert isinstance(user, User)
    assert user.id == generated_id
    assert user.email == f"dev-{generated_id}@trademind.local"
    assert user.display_name == "Development User"
    assert session.added == [user]
    assert session.commit_count == 1
    assert session.refresh_count == 1
