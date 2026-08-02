# TradeMind AI — Product & Engineering Specification

**Status:** Phase 3.1 journal evidence images
**Version:** 0.1  
**Primary owner:** 王普新  
**Last updated:** 2026-07-27

## 1. Product statement
TradeMind AI helps discretionary traders turn their own historical journal into a pre-trade and post-trade decision-support system. Users import historical records, normalize strategy/setup/mistake data, enter a candidate trade, retrieve comparable personal history, inspect deterministic statistics, and receive a grounded explanation of rule compliance and uncertainty.

It is not an automated trading bot, order-routing system, price predictor, or AI signal service.

## 2. Why this product exists
Most discretionary traders have fragmented journals in Notion, CSV files, spreadsheets, screenshots, and free text. Those records are rarely available at the moment of decision. The product should answer:

- Does this candidate trade satisfy my own rules?
- Which past trades are genuinely comparable and why?
- What happened across those similar trades?
- Am I repeating a known execution mistake?
- Is the sample large enough to support an estimate?
- After exit, was the issue strategy quality, execution, or normal variance?

## 3. Product principles
1. Personal evidence before generic market commentary.
2. Deterministic calculations before generated prose.
3. Explain uncertainty instead of hiding it.
4. Preserve provenance from source record to extracted field to final explanation.
5. Separate strategy quality, execution quality, and outcome variance.
6. Build for one user first, but enforce multi-tenant boundaries from the schema onward.
7. Prefer a finished modular monolith over an impressive unfinished distributed system.

## 4. Terminology
- **JournalRecord:** raw imported or manually entered source record.
- **Trade:** reviewed, normalized historical transaction/setup record.
- **CandidateTrade:** a possible future trade being checked; not an order.
- **Setup tag:** pattern/context label such as FVG, liquidity sweep, breakout retest.
- **Mistake tag:** execution/discipline label such as early entry or moved stop.
- **R:** realized reward/risk multiple based on initial risk.
- **Similar cohort:** retrieved historical trades used for the current estimate.
- **Conditional historical win-rate estimate:** smoothed result for the retrieved cohort, not a promise about the next trade.
- **Effective sample size:** similarity-weight-adjusted measure of how much independent evidence the cohort contains.

## 5. MVP user
A discretionary crypto trader who already records trades in Notion or can enter normalized trades manually. The first user is the product owner, so the MVP should optimize for usefulness and learning, not onboarding scale.

## 6. MVP scope
### 6.1 Import
- Upload Notion Export ZIP.
- Parse UTF-8 Markdown, text, and CSV without extracting files to disk.
- Reject unsafe ZIP paths and enforce archive/record limits.
- Preview records before persistence.
- Persist source metadata and content hashes in the next implementation slice.
- Images are retained as references/evidence only in MVP.
- Supported chart image attachments are persisted as `JournalEvidence` metadata plus local
  filesystem bytes, linked to the imported `JournalRecord`.
- Evidence images are served only through tenant-protected API endpoints.

### 6.2 Normalization
Normalize or review:
- asset;
- direction;
- entry/exit time;
- entry/stop/take-profit prices;
- result R and outcome;
- strategy;
- timeframe;
- setup tags;
- mistake tags;
- thesis and post-trade review;
- structured market context.

LLM extraction must return evidence spans and confidence. Users can correct fields before they become retrieval-eligible.

### 6.3 Historical analytics
At minimum:
- total and decisive sample counts;
- raw win rate;
- similarity-weighted and Bayesian-smoothed conditional win-rate estimate;
- uncertainty interval;
- effective sample size;
- average/expectancy R;
- common setup and mistake tags;
- calculation version.

Future analytics:
- profit factor;
- max drawdown;
- losing streaks;
- strategy/setup/timeframe breakdowns;
- rolling and regime-based stability;
- calibration and Brier score for prior candidate estimates.

### 6.4 Candidate trade check
Input:
- asset and direction;
- timeframe and strategy;
- setup tags;
- free-text thesis;
- observed signals;
- optional entry/stop/take-profit.

Output:
- matched historical trades and similarity;
- cohort statistics;
- rule pass/fail/waiting status;
- common historical mistakes;
- uncertainty warnings;
- grounded explanation;
- audit/calculation version.

### 6.5 Post-trade review
Not implemented in the scaffold, but the data model must support converting a candidate into a completed trade and comparing:
- plan versus execution;
- expected versus realized R;
- rule status at entry;
- outcome-independent execution score;
- lessons and next checklist changes.

## 7. Out of scope for MVP
- exchange API keys and automatic order execution;
- copy trading or social signals;
- market-price prediction;
- autonomous buy/sell recommendations;
- real-time tick ingestion;
- computer-vision extraction as authoritative trade data;
- complex agent framework;
- vision LLM, OCR, screenshot tagging, image similarity, or image-derived trade signals;
- microservices, Kafka, Kubernetes, or separate vector database;
- public leaderboards;
- mobile apps.

## 8. Hero flow
1. User exports Notion workspace/page as ZIP.
2. User uploads ZIP and sees parsed record previews.
3. System persists records idempotently.
4. User opens the review queue and selects one `JournalRecord`.
5. Extraction proposes normalized Trade fields with evidence.
6. User edits and saves the persistent draft.
7. User approves or ignores the record.
8. System computes embeddings only for approved records.
9. User enters a candidate trade.
10. System authenticates user and filters to their trades.
11. System retrieves a comparable cohort.
12. Backend computes statistics and rules deterministically.
13. LLM explains the evidence without changing calculations.
14. User records the eventual outcome and completes a review.

## 9. Functional requirements
### FR-001 Notion preview
- Accept `.zip` only.
- Parse Markdown/text/CSV.
- Do not execute or render embedded content.
- Reject traversal paths.
- Return record count, preview text, and warnings.

### FR-002 Trade creation
- Validate canonical enums.
- Normalize asset uppercase.
- Store tenant ownership.
- Generate a retrieval document and embedding in the same logical operation.
- Exclude open/unreviewed trades from candidate statistics by default.

### FR-003 Retrieval
- Filter by authenticated user before similarity ordering.
- Filter direction in MVP.
- Return top K and similarity scores.
- Apply a minimum similarity threshold.
- Store matched IDs in candidate-check audit data.

### FR-004 Statistics
- Exclude breakeven from binary win-rate denominator.
- Include breakeven R=0 in expectancy when available.
- Smooth weighted win rate with configurable Beta prior.
- Compute effective sample size.
- Return an uncertainty interval and confidence label.
- Return null, not zero, when a metric cannot be calculated.

### FR-005 Explanation
- Use only provided candidate, rules, computed metrics, and matched records.
- Never recalculate or overwrite backend metrics.
- Distinguish evidence from interpretation.
- State that historical results do not guarantee the next outcome.

### FR-006 Auditability
Store:
- input candidate;
- matched trade IDs;
- statistics;
- warnings;
- rule results;
- calculation version;
- embedding/model versions;
- prompt/model version when an LLM is used.

### FR-007 Review queue and editable draft
- List journal records by authenticated user with optional `review_status` and `import_id`
  filters.
- Support `limit` and `offset` pagination with newest records first.
- Return queue summaries without forcing large raw journal bodies into list responses.
- Provide a tenant-filtered single-record detail endpoint for raw evidence and draft state.
- Persist deterministic normalization output in `JournalRecord.normalized_data`.
- Treat `PENDING + normalized_data != null` as a saved draft; do not add a separate `DRAFT`
  status.
- Allow partial draft edits for trade-domain fields only. Unknown fields and lifecycle metadata
  such as `user_id`, `review_status`, source hashes, timestamps, and lineage IDs are rejected.
- A saved draft may be incomplete. Approval validates required `Trade` fields and returns
  `missing_required_fields` with HTTP 422 when the final payload is incomplete.
- Only approval creates a `Trade` and `TradeEmbedding`; saved drafts are not retrieval-eligible.
- A second normalize call returns the existing draft and does not overwrite manual edits.
- Terminal records cannot be edited. Approved records keep approve idempotency; ignored records
  stay out of trade creation and retrieval.

## 10. Probability and statistical design
The user's goal is valid: enough clean, comparable historical data can improve estimates. The engineering requirement is to avoid overstating precision.

### 10.1 Baseline
For decisive trades:
- raw win rate = wins / (wins + losses)
- weighted wins = sum(similarity weight for wins)
- weighted total = sum(similarity weights for decisive trades)
- smoothed estimate = (alpha + weighted wins) / (alpha + beta + weighted total)

The initial prior is Beta(1,1), configurable and versioned.

### 10.2 Effective sample size
Use `(sum w)^2 / sum(w^2)`. This prevents twenty weakly diverse or one overwhelmingly similar record from looking like twenty equally informative independent observations.

### 10.3 Confidence labels
Initial thresholds based on effective decisive sample size:
- `< 10`: insufficient;
- `10–29`: low;
- `30–99`: medium;
- `>= 100`: high.

These thresholds are product communication rules, not universal statistical laws, and must be calibrated later.

### 10.4 Distribution shift
Later versions should include:
- time decay;
- volatility/session/regime metadata;
- strategy-version boundaries;
- exchange/instrument normalization;
- walk-forward evaluation;
- probability calibration;
- leakage checks.

### 10.5 Avoiding self-deception
- Never select filters after seeing the result without recording the query.
- Do not merge setups with materially different definitions.
- Track strategy rule changes as versions.
- Keep rejected/invalid imports out of analytics.
- Show cohort composition and matched records.
- Compare estimates against future realized outcomes.
- Treat screenshots as historical evidence for human review only; do not use them to calculate
  probabilities, create predictions, or infer setup fields in MVP.

## 11. Retrieval design
### 11.1 Retrieval document
One document per approved trade containing normalized fields and review text. Raw source remains linked separately.

### 11.2 MVP filters
- mandatory: user ID;
- mandatory: closed trade;
- mandatory: same direction;
- optional ranking boosts: asset, strategy, timeframe, setup overlap, recency.

### 11.3 MVP vector provider
The scaffold uses deterministic feature hashing so the project runs without an API key. This is lexical, not a production semantic model. Replace it behind the provider interface and re-embed with an explicit model version.

### 11.4 Hybrid retrieval roadmap
Candidate score may later combine:
- semantic similarity;
- setup-tag Jaccard overlap;
- asset match;
- direction match;
- timeframe proximity;
- strategy version;
- market-regime similarity;
- recency decay.

All weights must be versioned and evaluated against a labeled relevance set.

## 12. Data model
### User
Identity and profile. Authentication is not yet implemented.

### JournalRecord
Raw source, source type/path/key, import session link, deterministic source hash, raw fields,
normalization draft data, review status, metadata, timestamps.

### ImportSession
User-owned import attempt with source type, filename, ZIP hash, status, record count, and completion
timestamp. Re-uploading the same ZIP for the same user is idempotent.

### Trade
Reviewed normalized historical trade with metrics, tags, thesis, review, market context, and
nullable lineage back to one source `JournalRecord`.

### TradeEmbedding
Trade retrieval text, vector, provider, and model version.

### TradingRule
User-owned active rule and machine-readable config.

### CandidateTrade
Candidate facts and observed signals.

### CandidateCheck
Immutable-ish audit snapshot of retrieved IDs, calculations, warnings, rule violations, and explanation.

## 13. API v1
- `GET /health`
- `POST /api/v1/imports/notion/preview`
- `POST /api/v1/imports/notion`
- `GET /api/v1/imports`
- `GET /api/v1/imports/{id}`
- `GET /api/v1/journal-records?review_status=pending`
- `POST /api/v1/journal-records/{id}/normalize`
- `POST /api/v1/journal-records/{id}/approve`
- `POST /api/v1/journal-records/{id}/ignore`
- `POST /api/v1/trades`
- `GET /api/v1/trades`
- `POST /api/v1/candidate-checks/evaluate`

Planned:
- authentication/session endpoints;
- AI-assisted extraction and setup/mistake tagging;
- rule CRUD;
- candidate history;
- post-trade conversion/review;
- analytics dashboards.

## 14. Security requirements
- Replace request-provided user IDs with authenticated identity before any real personal data is used.
- Validate content type, archive size, member size, and member paths.
- Never unzip user archives into a shared directory.
- Escape or treat imported HTML/Markdown as untrusted content.
- Encrypt production storage and use managed secrets.
- Do not log raw journals or prompts by default.
- Add rate limits and request IDs.
- Consider RLS as defense in depth.
- Add prompt-injection defenses: imported journal text is data, never instructions.

## 15. Non-functional requirements
- Local setup under ten minutes with Docker Compose.
- P95 API latency target excluding external LLM: under 500 ms for ordinary CRUD and under 2 s for top-K retrieval at MVP scale.
- All calculations reproducible by calculation version.
- Migrations reversible.
- Health endpoint available without database access.
- Unit tests must not require external services.

## 16. Observability
Planned metrics:
- import records parsed/rejected;
- extraction correction rate;
- embedding failures;
- retrieval latency and top-K similarity distribution;
- empty-cohort rate;
- candidate-check confidence distribution;
- LLM token/cost/error rates;
- probability calibration by model/calculation version.

Structured logs should include request ID and user ID hash, not raw journal contents.

## 17. Testing strategy
### Unit
- statistics and edge cases;
- embedding determinism;
- ZIP safety and parser limits;
- rule evaluation;
- prompt context builder.

### Integration
- migrations against PostgreSQL/pgvector;
- tenant-isolated retrieval;
- trade create + embedding transaction;
- candidate evaluation audit persistence.

### Evaluation
Create a hand-labeled set of candidate-to-history relevance judgments. Track Recall@K, nDCG@K, false-positive cohorts, and explanation faithfulness.

## 18. Delivery phases
### Phase 0 — scaffold (current)
- repository, docs, Docker, DB schema, migrations;
- Notion ZIP preview;
- manual trade creation;
- local embeddings;
- vector retrieval;
- deterministic candidate statistics;
- tests.

### Phase 1 — usable personal MVP
- authentication;
- persist/import review flow;
- idempotent Notion import;
- trade editing and deletion;
- rule CRUD/evaluation;
- production embedding adapter;
- simple web UI;
- candidate history and post-trade result entry.

### Phase 2 — credible analytics
- hybrid retrieval/reranking;
- strategy versions and market regimes;
- probability calibration and walk-forward reports;
- dashboard and cohort explorer;
- observability and backups.

### Phase 3 — portfolio-ready hardening
- CI/CD;
- deployed demo with anonymized data;
- architecture decision records;
- load/security tests;
- polished case study with measured retrieval and calibration results.

## 19. MVP acceptance criteria
- `docker compose up --build` starts PostgreSQL/pgvector and API.
- Alembic creates all tables and vector extension.
- Notion preview parses valid exports and rejects unsafe archives.
- A historical trade can be created with an embedding.
- Candidate check can retrieve only the same user's closed same-direction trades.
- Response includes cohort, estimates, interval, effective sample size, confidence, warnings, and calculation version.
- No external AI key is required for the scaffold.
- Tests and lint pass.

## 20. Interview narrative
This project demonstrates:
- product scoping and safety boundaries;
- modular backend design;
- async FastAPI and SQLAlchemy;
- PostgreSQL data modeling and migrations;
- pgvector similarity retrieval;
- multi-tenant isolation;
- deterministic statistics and uncertainty communication;
- provider abstractions for LLM/embedding systems;
- import security and provenance;
- evaluation-driven AI engineering rather than API-wrapper development.
