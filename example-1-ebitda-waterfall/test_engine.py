"""
Unit and integration tests for M&A Due Diligence Financial Engine.
"""

import pytest
from financial_engine import (
    DueDiligenceEngine,
    AdjustmentType,
    AdjustmentCategory,
    build_sample_deal,
)


def test_qoe_reconciliation():
    engine = build_sample_deal()
    qoe = engine.compute_quality_of_earnings()

    # Reported: 8,200,000
    # Add-backs: 650k + 820k + 480k + 340k = 2,290,000
    # Deductions: 290,000
    # Net adjustments: +2,000,000
    # Adjusted EBITDA: 10,200,000
    assert qoe.reported_ebitda == 8_200_000
    assert qoe.adjusted_ebitda == 10_200_000
    assert len(qoe.adjustments) == 5

    # Check waterfall consistency
    assert qoe.bridge_waterfall[0]["cumulative"] == 8_200_000
    assert qoe.bridge_waterfall[-1]["cumulative"] == 10_200_000

    # Margin check
    assert pytest.approx(qoe.ebitda_margin_reported, rel=1e-4) == 8_200_000 / 42_500_000
    assert pytest.approx(qoe.ebitda_margin_adjusted, rel=1e-4) == 10_200_000 / 42_500_000


def test_monte_carlo_statistics_and_reproducibility():
    engine = build_sample_deal()
    res1 = engine.run_monte_carlo_risk_simulation(iterations=2000, seed=123)
    res2 = engine.run_monte_carlo_risk_simulation(iterations=2000, seed=123)

    assert res1.iterations == 2000
    assert res1.mean_ebitda == res2.mean_ebitda
    assert res1.p50 == res2.p50
    assert res1.var_95 == res2.var_95
    assert res1.cvar_95 >= res1.var_95

    # Percentiles monotonicity
    assert res1.p10 <= res1.p25 <= res1.p50 <= res1.p75 <= res1.p90
    assert len(res1.distribution_bins) == 20


def test_invalid_inputs_raise():
    with pytest.raises(ValueError, match="revenue must be positive"):
        DueDiligenceEngine(reported_revenue=-100, reported_ebitda=50)

    engine = DueDiligenceEngine(reported_revenue=1_000_000, reported_ebitda=200_000)
    with pytest.raises(ValueError, match="non-negative"):
        engine.add_adjustment(
            "Invalid", -500, AdjustmentType.ADD_BACK, AdjustmentCategory.NON_RECURRING, 0.9, ""
        )

    with pytest.raises(ValueError, match="between 0.0 and 1.0"):
        engine.add_adjustment(
            "Invalid", 500, AdjustmentType.ADD_BACK, AdjustmentCategory.NON_RECURRING, 1.5, ""
        )
