# AGENTS.md — Codex execution contract

## Mission
Build TradeMind AI as a trustworthy personal trading intelligence system. The product imports a user's own trading records, structures them, retrieves comparable historical trades, computes deterministic statistics, and uses an LLM only for extraction and grounded explanation.

## Non-negotiable boundaries
- Do not implement auto-trading, order execution, price prediction, or AI signal generation.
- Never let the LLM calculate win rate, average R, expectancy, sample size, drawdown, position size, or monetary totals.
- Every tenant-scoped query must filter by `user_id` before retrieval or aggregation.
- Preserve source evidence for LLM-extracted fields; use null rather than inventing missing values.
- Report uncertainty, effective sample size, and calculation version with every probability estimate.
- Treat screenshots as evidence/display in MVP, not as a primary source of numerical truth.
- Never expose one user's journal, embedding, or derived statistic to another user.

## Current stack
- Python 3.12
- FastAPI
- SQLAlchemy 2.x async + psycopg 3
- PostgreSQL + pgvector
- Alembic
- Pydantic v2
- pytest + Ruff
- Docker Compose

## Architecture rules
- Keep the MVP a modular monolith. Do not introduce microservices, Kafka, Kubernetes, or a separate vector database without a measured need.
- Vendor SDKs belong behind ports/adapters in `services/llm` or `services/embeddings`.
- Domain calculations must be pure functions with unit tests.
- API routers should orchestrate; they should not contain statistical formulas or prompt logic.
- Use database constraints and explicit indexes. Do not rely on application code alone for isolation/integrity.
- Add a migration for every schema change.

## MVP hero flow
1. Upload Notion Export ZIP.
2. Parse Markdown/CSV into `JournalRecord` candidates.
3. Extract and review normalized `Trade` fields.
4. Build one embedding document per trade.
5. Enter a `CandidateTrade`.
6. Retrieve the user's similar historical trades.
7. Compute sample size, effective sample size, smoothed conditional win-rate estimate, interval, average R, and expectancy.
8. Apply user-defined rules.
9. Generate a grounded explanation with citations to matched trade IDs/evidence.

## Definition of done for a change
- Acceptance criteria are documented.
- Migrations are reversible.
- Unit/integration tests cover success and failure paths.
- `ruff check .` and `pytest` pass.
- README or API docs are updated when behavior changes.
- No secrets or personal trading data are committed.

## Immediate implementation order
1. Finish authentication and tenant ownership checks.
2. Persist Notion imports with idempotency and review states.
3. Add deterministic trade-field extraction contract and a mock provider.
4. Add rule CRUD and rule evaluation.
5. Improve retrieval with metadata filters and hybrid scoring.
6. Add evaluation fixtures and retrieval-quality metrics.
7. Add a minimal Next.js UI only after the backend flow is stable.

Read `SPEC.md` before changing product behavior and `docs/ARCHITECTURE.md` before changing boundaries.
