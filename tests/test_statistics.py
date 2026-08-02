import pytest

from trademind.models.enums import ConfidenceLabel, TradeOutcome
from trademind.services.statistics import HistoricalSample, calculate_candidate_statistics


def test_empty_samples_are_insufficient() -> None:
    result = calculate_candidate_statistics([])

    assert result.sample_size == 0
    assert result.estimated_win_rate is None
    assert result.confidence == ConfidenceLabel.INSUFFICIENT


def test_bayesian_estimate_and_r_expectancy() -> None:
    samples = [
        HistoricalSample(TradeOutcome.WIN, 2.0, 1.0),
        HistoricalSample(TradeOutcome.WIN, 1.0, 1.0),
        HistoricalSample(TradeOutcome.LOSS, -1.0, 1.0),
        HistoricalSample(TradeOutcome.BREAKEVEN, 0.0, 1.0),
    ]

    result = calculate_candidate_statistics(samples, prior_alpha=1.0, prior_beta=1.0)

    assert result.sample_size == 4
    assert result.decisive_sample_size == 3
    assert result.raw_win_rate == pytest.approx(2 / 3)
    assert result.estimated_win_rate == pytest.approx(3 / 5)
    assert result.expectancy_r == pytest.approx(0.5)
    assert result.confidence == ConfidenceLabel.INSUFFICIENT
