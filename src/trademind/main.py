from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import ORJSONResponse

from trademind.api.routers import candidates, health, imports, journal_records, trades
from trademind.core.config import get_settings

settings = get_settings()

app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    default_response_class=ORJSONResponse,
    debug=settings.app_debug,
    description=(
        "Personal trading intelligence API. It estimates historical conditional outcomes "
        "and explains evidence; it does not provide financial advice or trade signals."
    ),
)

if settings.cors_allowed_origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_allowed_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PATCH", "OPTIONS"],
        allow_headers=["Content-Type", "X-User-Id"],
    )

app.include_router(health.router)
app.include_router(imports.router, prefix=settings.api_v1_prefix)
app.include_router(journal_records.router, prefix=settings.api_v1_prefix)
app.include_router(trades.router, prefix=settings.api_v1_prefix)
app.include_router(candidates.router, prefix=settings.api_v1_prefix)
