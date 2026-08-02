from __future__ import annotations

from typing import Any

from sqlalchemy import Float
from sqlalchemy.types import UserDefinedType

try:
    from pgvector.sqlalchemy import VECTOR as VECTOR
except ModuleNotFoundError:

    class VECTOR(UserDefinedType[list[float]]):  # type: ignore[no-redef]
        """Test/import fallback when pgvector-python is unavailable.

        Production installs the real `pgvector` dependency. This fallback only
        gives SQLAlchemy the PostgreSQL `vector(n)` type and distance operator
        so pure unit tests and static imports do not require the optional wheel.
        """

        cache_ok = True

        def __init__(self, dim: int) -> None:
            self.dim = dim

        def get_col_spec(self, **_kw: Any) -> str:
            return f"VECTOR({self.dim})"

        class comparator_factory(UserDefinedType.Comparator[list[float]]):
            def cosine_distance(self, other: list[float]) -> Any:
                return self.op("<=>", return_type=Float)(other)
