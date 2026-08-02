from __future__ import annotations

import math
from dataclasses import dataclass

from trademind.models.enums import ConfidenceLabel, TradeOutcome

CALCULATION_VERSION = "bayesian-weighted-v1"


@dataclass(frozen=True)
class HistoricalSample:
    outcome: TradeOutcome
    result_r: float | None
    similarity: float


@dataclass(frozen=True)
class CandidateStatistics:
    sample_size: int
    decisive_sample_size: int
    effective_sample_size: float
    raw_win_rate: float | None
    estimated_win_rate: float | None
    interval_low: float | None
    interval_high: float | None
    average_r: float | None
    expectancy_r: float | None
    confidence: ConfidenceLabel
    warnings: list[str]


def _confidence(effective_decisive_n: float) -> ConfidenceLabel:
    if effective_decisive_n < 10:
        return ConfidenceLabel.INSUFFICIENT
    if effective_decisive_n < 30:
        return ConfidenceLabel.LOW
    if effective_decisive_n < 100:
        return ConfidenceLabel.MEDIUM
    return ConfidenceLabel.HIGH


def _wilson_interval(p: float, n: float, z: float = 1.96) -> tuple[float, float]:
    if n <= 0:
        return (0.0, 1.0)
    denominator = 1 + (z * z / n)
    center = (p + z * z / (2 * n)) / denominator
    margin = z * math.sqrt((p * (1 - p) / n) + (z * z / (4 * n * n))) / denominator
    return (max(0.0, center - margin), min(1.0, center + margin))


def calculate_candidate_statistics(
    samples: list[HistoricalSample],
    *,
    prior_alpha: float = 1.0,
    prior_beta: float = 1.0,
) -> CandidateStatistics:
    warnings: list[str] = []
    if not samples:
        return CandidateStatistics(
            sample_size=0,
            decisive_sample_size=0,
            effective_sample_size=0.0,
            raw_win_rate=None,
            estimated_win_rate=None,
            interval_low=None,
            interval_high=None,
            average_r=None,
            expectancy_r=None,
            confidence=ConfidenceLabel.INSUFFICIENT,
            warnings=["找不到可比較的歷史交易，無法估計條件式勝率。"],
        )

    weights = [max(0.01, min(1.0, sample.similarity)) for sample in samples]
    total_weight = sum(weights)
    effective_n = (total_weight * total_weight) / sum(weight * weight for weight in weights)

    decisive = [
        (sample, weight)
        for sample, weight in zip(samples, weights, strict=True)
        if sample.outcome in {TradeOutcome.WIN, TradeOutcome.LOSS}
    ]
    decisive_count = len(decisive)

    if decisive:
        decisive_weight = sum(weight for _, weight in decisive)
        weighted_wins = sum(
            weight for sample, weight in decisive if sample.outcome == TradeOutcome.WIN
        )
        raw_wins = sum(1 for sample, _ in decisive if sample.outcome == TradeOutcome.WIN)
        raw_win_rate = raw_wins / decisive_count
        estimated_win_rate = (prior_alpha + weighted_wins) / (
            prior_alpha + prior_beta + decisive_weight
        )
        decisive_effective_n = (decisive_weight * decisive_weight) / sum(
            weight * weight for _, weight in decisive
        )
        interval_low, interval_high = _wilson_interval(
            estimated_win_rate, decisive_effective_n
        )
    else:
        raw_win_rate = None
        estimated_win_rate = None
        decisive_effective_n = 0.0
        interval_low = None
        interval_high = None
        warnings.append("相似交易沒有已結束的勝負樣本。")

    r_samples = [
        (sample.result_r, weight)
        for sample, weight in zip(samples, weights, strict=True)
        if sample.result_r is not None
    ]
    if r_samples:
        r_weight = sum(weight for _, weight in r_samples)
        weighted_r = sum(result_r * weight for result_r, weight in r_samples)
        average_r = weighted_r / r_weight
        expectancy_r = average_r
    else:
        average_r = None
        expectancy_r = None
        warnings.append("相似交易缺少 R 倍數，無法計算平均 R 與期望值。")

    confidence = _confidence(decisive_effective_n)
    if confidence == ConfidenceLabel.INSUFFICIENT:
        warnings.append("有效樣本數低於 10，結果只能作為紀律檢查線索。")
    elif confidence == ConfidenceLabel.LOW:
        warnings.append("有效樣本數仍偏低，請勿把估計值視為穩定勝率。")

    if (
        interval_low is not None
        and interval_high is not None
        and interval_high - interval_low > 0.25
    ):
        warnings.append("勝率區間很寬，代表估計不確定性高。")

    warnings.append("市場分布會改變；歷史相似樣本不等於下一筆交易的真實機率。")

    return CandidateStatistics(
        sample_size=len(samples),
        decisive_sample_size=decisive_count,
        effective_sample_size=effective_n,
        raw_win_rate=raw_win_rate,
        estimated_win_rate=estimated_win_rate,
        interval_low=interval_low,
        interval_high=interval_high,
        average_r=average_r,
        expectancy_r=expectancy_r,
        confidence=confidence,
        warnings=warnings,
    )
