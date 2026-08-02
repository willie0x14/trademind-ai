from __future__ import annotations

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "TradeMind AI"
    app_env: str = "development"
    app_debug: bool = True
    api_v1_prefix: str = "/api/v1"
    cors_allowed_origins: list[str] = Field(
        default_factory=lambda: ["http://localhost:5173", "http://127.0.0.1:5173"]
    )

    database_url: str = (
        "postgresql+psycopg://trademind:trademind@localhost:5432/trademind"
    )
    database_echo: bool = False
    evidence_storage_root: str = "storage/journal-evidence"

    embedding_provider: str = "hash"
    embedding_dimensions: int = Field(default=1536, ge=16, le=4096)

    candidate_top_k: int = Field(default=20, ge=1, le=100)
    min_retrieval_similarity: float = Field(default=0.05, ge=-1.0, le=1.0)
    bayesian_prior_alpha: float = Field(default=1.0, gt=0)
    bayesian_prior_beta: float = Field(default=1.0, gt=0)

    @property
    def sync_database_url(self) -> str:
        return self.database_url.replace("+psycopg_async", "+psycopg")


@lru_cache
def get_settings() -> Settings:
    return Settings()
