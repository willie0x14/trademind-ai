from __future__ import annotations

from fastapi import APIRouter

from trademind.api.deps import AppSettings, CurrentUser, DbSession, EmbeddingProviderDep
from trademind.models.entities import CandidateCheck, CandidateTrade
from trademind.schemas.candidates import (
    CandidateCheckResponse,
    CandidateTradeInput,
    MatchedTrade,
)
from trademind.services.candidate_checks import build_candidate_explanation
from trademind.services.embeddings import build_candidate_embedding_text
from trademind.services.retrieval import retrieve_similar_trades
from trademind.services.statistics import (
    CALCULATION_VERSION,
    HistoricalSample,
    calculate_candidate_statistics,
)

router = APIRouter(prefix="/candidate-checks", tags=["candidate-checks"])


@router.post("/evaluate", response_model=CandidateCheckResponse)
async def evaluate_candidate(
    payload: CandidateTradeInput,
    db: DbSession,
    provider: EmbeddingProviderDep,
    settings: AppSettings,
    current_user: CurrentUser,
) -> CandidateCheckResponse:
    candidate = CandidateTrade(user_id=current_user.id, **payload.model_dump(exclude={"top_k"}))
    db.add(candidate)
    await db.flush()

    content = build_candidate_embedding_text(
        asset=payload.asset,
        direction=payload.direction.value,
        timeframe=payload.timeframe,
        strategy=payload.strategy,
        setup_tags=payload.setup_tags,
        thesis=payload.thesis,
        observed_signals=payload.observed_signals,
    )
    query_embedding = await provider.embed(content)
    matches = await retrieve_similar_trades(
        db,
        user_id=current_user.id,
        query_embedding=query_embedding,
        direction=payload.direction,
        top_k=payload.top_k or settings.candidate_top_k,
        min_similarity=settings.min_retrieval_similarity,
    )
    statistics = calculate_candidate_statistics(
        [
            HistoricalSample(
                outcome=match.outcome,
                result_r=match.result_r,
                similarity=match.similarity,
            )
            for match in matches
        ],
        prior_alpha=settings.bayesian_prior_alpha,
        prior_beta=settings.bayesian_prior_beta,
    )
    explanation = build_candidate_explanation(
        asset=payload.asset,
        statistics=statistics,
        matches=matches,
    )

    check = CandidateCheck(
        candidate_trade_id=candidate.id,
        user_id=current_user.id,
        sample_size=statistics.sample_size,
        decisive_sample_size=statistics.decisive_sample_size,
        effective_sample_size=statistics.effective_sample_size,
        raw_win_rate=statistics.raw_win_rate,
        estimated_win_rate=statistics.estimated_win_rate,
        interval_low=statistics.interval_low,
        interval_high=statistics.interval_high,
        average_r=statistics.average_r,
        expectancy_r=statistics.expectancy_r,
        confidence=statistics.confidence,
        matched_trade_ids=[str(match.trade_id) for match in matches],
        rule_violations=[],
        explanation=explanation,
        calculation_version=CALCULATION_VERSION,
    )
    db.add(check)
    await db.commit()

    return CandidateCheckResponse(
        check_id=check.id,
        candidate_trade_id=candidate.id,
        sample_size=statistics.sample_size,
        decisive_sample_size=statistics.decisive_sample_size,
        effective_sample_size=statistics.effective_sample_size,
        raw_win_rate=statistics.raw_win_rate,
        estimated_win_rate=statistics.estimated_win_rate,
        interval_low=statistics.interval_low,
        interval_high=statistics.interval_high,
        average_r=statistics.average_r,
        expectancy_r=statistics.expectancy_r,
        confidence=statistics.confidence,
        matched_trades=[
            MatchedTrade(
                trade_id=match.trade_id,
                asset=match.asset,
                direction=match.direction,
                outcome=match.outcome,
                result_r=match.result_r,
                similarity=match.similarity,
                setup_tags=match.setup_tags,
                mistake_tags=match.mistake_tags,
            )
            for match in matches
        ],
        warnings=statistics.warnings,
        explanation=explanation,
        calculation_version=CALCULATION_VERSION,
    )
