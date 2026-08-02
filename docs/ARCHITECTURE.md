# Architecture

## System shape
TradeMind AI starts as a modular monolith because the main risk is product correctness, data quality, and retrieval quality—not service throughput. FastAPI owns HTTP orchestration, PostgreSQL owns transactional data and tenant isolation, and pgvector stores embeddings beside the source entities.

```text
Notion ZIP / manual trade
        |
        v
Importer -> JournalRecord -> editable draft -> reviewed Trade -> Embedding
        |          |
        |          v
        +----> JournalEvidence -> LocalEvidenceStorage
                                              |
CandidateTrade -> query embedding -> tenant filter -> vector retrieval
                                              |
                                              v
                          deterministic statistics + rule engine
                                              |
                                              v
                              grounded LLM explanation
```

## Module boundaries
- `api/routers`: request validation and orchestration.
- `models`: persistence schema only.
- `schemas`: API contracts.
- `services/importers`: untrusted file parsing and normalization.
- `services/evidence_storage`: local evidence file persistence behind a small replaceable port.
- `services/embeddings`: provider-neutral embedding port/adapters.
- `services/retrieval`: tenant-scoped similarity search.
- `services/statistics`: deterministic probability and R calculations.
- `services/llm`: structured extraction/explanation port/adapters.
- `prompts`: versioned prompt contracts, never business calculations.

## Data isolation
Every user-owned table has `user_id`. Retrieval queries filter `Trade.user_id` before ordering by vector distance. Production must additionally use authenticated identity instead of accepting arbitrary `user_id` request values. PostgreSQL Row Level Security is a Phase 2 defense-in-depth option, not a substitute for application authorization.

Persistent Notion imports write `ImportSession` and pending `JournalRecord` rows only. Imported
raw records are not retrieval-eligible until a user normalizes/reviews and approves them into a
`Trade`. Approval creates the trade, builds the embedding through the existing provider pipeline,
marks the source journal record reviewed, and commits those changes together.

Notion image attachments are stored as `JournalEvidence`, not inside JSONB or PostgreSQL binary
columns. The database row stores tenant ownership, import/session lineage, original filename,
source path, content type, byte size, and source hash. The image bytes live under local
`storage/journal-evidence/` in development through `LocalEvidenceStorage`. Routers do not open
arbitrary paths directly; they resolve evidence through the storage abstraction after the database
query has already filtered by `user_id`.

The deterministic journal normalizer is conservative: it maps explicit fields and simple aliases,
keeps unknown facts null, records warnings, and allows approve-time overrides. It does not infer
strategy, semantic setup tags, mistakes, or outcomes from free text.

`JournalRecord.normalized_data` is the persisted review draft. The first normalize call creates
that draft and stores `normalization_warnings`/`normalized_at`; later normalize calls return the
stored draft without overwriting manual edits. `PATCH /journal-records/{id}/draft` applies partial
trade-field edits while keeping ownership, source metadata, lifecycle state, and lineage IDs
server-controlled. Saving a draft never creates a `Trade` or embedding.

Review status stays intentionally small:
- `PENDING` may be normalized, edited, approved, or ignored.
- `PENDING` plus non-null `normalized_data` means a draft exists.
- `REVIEWED` cannot be edited or ignored; approve is idempotent and returns the existing trade.
- `IGNORED` cannot be edited or approved.

All review queue, detail, normalize, draft edit, approve, and ignore queries filter by `user_id`
at the database query boundary before returning records or mutating state.

Evidence metadata and image download endpoints apply the same tenant boundary:
`JournalRecord.id + user_id` is checked first, then `JournalEvidence.id + journal_record_id +
user_id`. Local files are never public-served from `/storage`, and `storage_path` is not exposed
to clients.

## Retrieval strategy
MVP:
1. Build one normalized document per trade.
2. Create a vector for the candidate.
3. Filter by user and trade direction.
4. Retrieve top K by cosine distance.
5. Drop records below minimum similarity.
6. Weight statistics by similarity.

Next:
- metadata score for setup/timeframe/asset/strategy matches;
- recency or regime decay;
- lexical + vector hybrid retrieval;
- reranker;
- offline retrieval evaluation set.

## Probability model
The API reports a historical conditional estimate, not a true current-market probability.

MVP calculation:
- raw win rate uses decisive outcomes only: wins / (wins + losses);
- similarity-weighted wins feed a Beta prior for smoothing;
- effective sample size penalizes concentrated weights;
- Wilson-style interval communicates uncertainty;
- expectancy uses similarity-weighted realized R, including breakeven trades.

The result always includes calculation version, sample size, effective sample size, confidence label, and warnings.

## LLM boundary
LLM responsibilities:
- extract candidate fields from prose;
- classify setup/mistake tags with evidence;
- explain matched records and rule status;
- draft post-trade review questions.

Code responsibilities:
- identity and authorization;
- arithmetic and statistics;
- retrieval filters;
- deduplication and idempotency;
- data validation;
- rule pass/fail checks;
- audit logs.
