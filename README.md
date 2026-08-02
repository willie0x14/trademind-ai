# TradeMind AI

Personal trading intelligence built from **your own reviewed trade history**.

TradeMind AI imports journal records, normalizes trades, retrieves comparable historical setups, calculates deterministic statistics, and produces grounded explanations. It is designed for pre-trade discipline and post-trade review—not order execution, price prediction, or AI signals.

## Current scaffold

Implemented:
- FastAPI modular monolith;
- PostgreSQL + pgvector schema and Alembic migration;
- safe Notion ZIP preview for Markdown/text/CSV;
- persistent Notion ZIP imports into pending `JournalRecord` staging rows;
- review queue, single-record detail, persistent editable normalization drafts, and
  approve/ignore workflow;
- imported chart screenshot evidence persisted as local files with tenant-protected metadata
  and image APIs;
- manual historical trade creation;
- local development authentication via `X-User-Id`;
- deterministic local embeddings with a provider interface;
- tenant-filtered vector retrieval;
- similarity-weighted candidate statistics;
- Bayesian-smoothed conditional win-rate estimate;
- effective sample size, uncertainty interval, confidence, average R, and expectancy;
- candidate-check audit records;
- unit tests and Docker Compose.

Not implemented yet:
- production authentication;
- AI extraction and setup/mistake tagging;
- production semantic embedding adapter;
- LLM extraction/explanation adapter;
- user rule CRUD/evaluation;
- production image storage provider.

Read [`SPEC.md`](SPEC.md) for the product contract and [`AGENTS.md`](AGENTS.md) before asking Codex to implement the next slice.

## Important interpretation

The displayed win rate is a **historical conditional estimate for a retrieved cohort**. It is not the unknowable “true win probability” of the next trade. Every result includes sample size, effective sample size, interval, confidence, and warnings so historical data informs discipline without pretending the market is stationary.

## Architecture

```text
Notion ZIP / manual input
        |
        v
JournalRecord -> reviewed Trade -> embedding in pgvector
                                      |
CandidateTrade -> tenant filter -> similar history
                                      |
                         deterministic statistics
                                      |
                         grounded explanation
```

The scaffold follows FastAPI's multi-file/router structure and SQLAlchemy 2.x async patterns. pgvector keeps vector search in PostgreSQL beside transactional data, and the Python integration supports SQLAlchemy cosine-distance queries.

## Quick start with Docker

```bash
cp .env.example .env
docker compose up --build
```

Open:
- API docs: `http://localhost:8000/docs`
- Health: `http://localhost:8000/health`

The Compose stack uses the pgvector PostgreSQL image line for PostgreSQL 17.

## Local development

Requirements:
- Python 3.12
- PostgreSQL with pgvector, or Docker
- Node.js and npm for the frontend

```bash
cp .env.example .env
python -m venv .venv
source .venv/bin/activate
make install
make migrate
make dev
```

In a second terminal:

```bash
cd frontend
npm install
npm run dev
```

Open:
- Backend API: `http://localhost:8000`
- Frontend MVP: `http://localhost:5173`

The frontend uses the local development auth adapter. Paste a seeded user UUID into the
Development User field; every API request sends it as `X-User-Id`.

Checks:

```bash
make lint
make test
make typecheck

cd frontend
npm run test
npm run build
```

## Seed demo history

Start the database, run migrations, then:

```bash
make seed
```

The script prints a demo user id and inserts eight BTC long trades. Use that id as the
`X-User-Id` header:

For a clean development user without seeded trades, run:

```bash
make seed-new-user
```

This prints `New dev user id: <UUID>`. Paste that UUID into the frontend Development User
field when you want to import or review data without adding demo BTC history.

```bash
curl -X POST http://localhost:8000/api/v1/candidate-checks/evaluate \
  -H 'Content-Type: application/json' \
  -H 'X-User-Id: DEMO_USER_UUID' \
  --data @data/sample_candidate.json
```

## API examples

### Preview a Notion export

```bash
curl -X POST http://localhost:8000/api/v1/imports/notion/preview \
  -F 'file=@/path/to/notion-export.zip'
```

### Persist a Notion export

Import stores raw records as `JournalRecord` rows with `review_status=pending`. It does not
create trades or embeddings. Supported Notion image attachments are stored as `JournalEvidence`
metadata in PostgreSQL and image bytes under local `storage/journal-evidence/`.

```bash
curl -X POST http://localhost:8000/api/v1/imports/notion \
  -H 'X-User-Id: DEMO_USER_UUID' \
  -F 'file=@/path/to/notion-export.zip'

curl -H 'X-User-Id: DEMO_USER_UUID' \
  'http://localhost:8000/api/v1/journal-records?review_status=pending&limit=20&offset=0'

curl -H 'X-User-Id: DEMO_USER_UUID' \
  http://localhost:8000/api/v1/journal-records/JOURNAL_RECORD_ID/evidence

curl -H 'X-User-Id: DEMO_USER_UUID' \
  http://localhost:8000/api/v1/journal-records/JOURNAL_RECORD_ID/evidence/EVIDENCE_ID \
  --output /tmp/trademind-evidence.png
```

### Review an imported journal record

Normalization is deterministic and conservative. Unknown fields remain null with warnings.
The first normalize call persists `normalized_data` as the editable draft. Later normalize calls
return the saved draft without overwriting manual edits. Draft saves do not create trades or
embeddings; only approve creates a reviewed `Trade`, builds an embedding, and makes the trade
eligible for candidate retrieval.

```bash
curl -H 'X-User-Id: DEMO_USER_UUID' \
  'http://localhost:8000/api/v1/journal-records?review_status=pending&limit=20&offset=0'

curl -H 'X-User-Id: DEMO_USER_UUID' \
  http://localhost:8000/api/v1/journal-records/JOURNAL_RECORD_ID

curl -X POST http://localhost:8000/api/v1/journal-records/JOURNAL_RECORD_ID/normalize \
  -H 'X-User-Id: DEMO_USER_UUID'

curl -X PATCH http://localhost:8000/api/v1/journal-records/JOURNAL_RECORD_ID/draft \
  -H 'Content-Type: application/json' \
  -H 'X-User-Id: DEMO_USER_UUID' \
  -d '{
    "strategy": "ICT",
    "setup_tags": ["liquidity_sweep", "mss"],
    "mistake_tags": [],
    "timeframe": "5m"
  }'

curl -X POST http://localhost:8000/api/v1/journal-records/JOURNAL_RECORD_ID/approve \
  -H 'Content-Type: application/json' \
  -H 'X-User-Id: DEMO_USER_UUID' \
  -d '{"overrides":{"strategy":"ICT"}}'

curl -X POST http://localhost:8000/api/v1/journal-records/JOURNAL_RECORD_ID/ignore \
  -H 'X-User-Id: DEMO_USER_UUID'
```

## Frontend MVP flow

Use `http://localhost:5173` for the browser workflow:

1. Save the local Development User UUID.
2. Import a Notion ZIP.
3. Open pending records in Review.
4. Inspect chart image thumbnails plus raw fields and raw text.
5. Normalize one record into an editable draft.
6. Edit and save the draft.
7. Approve the record into a reviewed trade, or ignore it.
8. Evaluate a candidate trade against reviewed history.

## Journal evidence images

`JournalEvidence` represents imported historical evidence attachments linked to a
`JournalRecord`. Phase 3.1 stores `.png`, `.jpg`, `.jpeg`, and `.webp` files locally in
development, records metadata in PostgreSQL, and serves image bytes only through authenticated
record-scoped API endpoints. The API never exposes local storage paths.

Local storage is behind `LocalEvidenceStorage`, so production can replace it with an S3/GCS-compatible
provider later without changing router behavior. `storage/` is ignored by Git and must not be
committed.

### Create a historical trade

A user row must exist first. Local development auth uses `X-User-Id`; the server verifies
that user exists and uses it as the owner.

```bash
curl -X POST http://localhost:8000/api/v1/trades \
  -H 'Content-Type: application/json' \
  -H 'X-User-Id: DEMO_USER_UUID' \
  -d '{
    "asset": "BTCUSDT",
    "direction": "long",
    "timeframe": "15m",
    "strategy": "ICT",
    "setup_tags": ["liquidity_sweep", "mss", "fvg"],
    "mistake_tags": [],
    "result_r": 2.1,
    "outcome": "win",
    "thesis": "4H bullish bias, sweep then displacement.",
    "review": "Waited for confirmation.",
    "market_context": {"htf_bias": "bullish"}
  }'
```

## Probability calculation v1

For the retrieved same-user cohort:
- binary raw win rate excludes breakeven/open trades;
- similarity weights influence the estimate;
- Beta(1,1) smoothing reduces extreme small-sample claims;
- effective sample size penalizes concentrated weights;
- a Wilson-style interval communicates uncertainty;
- expectancy is the weighted mean realized R where R exists.

See `docs/ARCHITECTURE.md` and `SPEC.md` for formulas, assumptions, and future calibration work.

## Embeddings

`HashEmbeddingProvider` is intentionally dependency-free and deterministic. It is feature hashing, not a production semantic model. Its purpose is to make the full local flow runnable without an API key. Add a provider adapter, version it, re-embed historical trades, and evaluate retrieval before calling it production-ready.

## Security gaps before real personal data

Do not deploy this scaffold publicly yet. First:
- replace local `X-User-Id` auth with production authentication;
- encrypt production storage and redact logs;
- add request limits and prompt-injection controls.

## Next Codex task

Give Codex this instruction from the repository root:

```text
Read AGENTS.md, SPEC.md, and docs/ARCHITECTURE.md. Implement the next persistence slice for Notion imports with idempotency and review states. Keep tenant ownership derived from authenticated identity; do not add a frontend or external auth vendor yet.
```

## License

MIT
