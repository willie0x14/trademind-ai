from __future__ import annotations

import asyncio
import uuid
from collections.abc import Callable

from sqlalchemy.ext.asyncio import AsyncSession

from trademind.db.session import get_session_factory
from trademind.models.entities import User


async def create_new_dev_user(
    db: AsyncSession,
    *,
    id_factory: Callable[[], uuid.UUID] = uuid.uuid4,
) -> User:
    user_id = id_factory()
    user = User(
        id=user_id,
        email=f"dev-{user_id}@trademind.local",
        display_name="Development User",
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user


async def main() -> None:
    async with get_session_factory()() as db:
        user = await create_new_dev_user(db)
    print(f"New dev user id: {user.id}")


if __name__ == "__main__":
    asyncio.run(main())
