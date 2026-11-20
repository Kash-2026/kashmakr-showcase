"""
Unit and integration tests for B2B SaaS NRR Waterfall & Usage-Based Billing Engine.
"""

import pytest
from nrr_waterfall import (
    SaaSRevenueAndBillingEngine,
    CohortPeriodMetrics,
    UsagePlan,
    PricingTier,
    TierType,
    build_enterprise_saas_portfolio,
)


def test_nrr_grr_calculations():
    cohort = CohortPeriodMetrics(
        cohort_period="2024-Q1",
        starting_arr=10_000_000,
        expansion_arr=2_000_000,
        contraction_arr=400_000,
        churned_arr=200_000,
        new_logo_arr=1_500_000,
    )

    # Net retained = 10M + 2M - 0.4M - 0.2M = 11.4M
    # NRR = 11.4M / 10M = 114.0%
    # GRR = (10M - 0.4M - 0.2M) / 10M = 94.0%
    # Ending ARR = 11.4M + 1.5M = 12.9M
    assert cohort.net_retained_arr == 11_400_000
    assert pytest.approx(cohort.nrr_percentage, rel=1e-4) == 114.0
    assert pytest.approx(cohort.grr_percentage, rel=1e-4) == 94.0
    assert cohort.ending_arr == 12_900_000


def test_portfolio_waterfall_aggregation():
    engine = build_enterprise_saas_portfolio()
    waterfall = engine.calculate_nrr_waterfall()

    assert len(waterfall) == 7
    start_step = waterfall[0]
    ending_step = waterfall[-1]

    # Total Starting ARR = 12.4M + 15.53M + 19.48M + 24.5M = 71.91M
    assert start_step["amount"] == 71_910_000
    assert ending_step["amount"] > start_step["amount"]

    subtotal = [w for w in waterfall if w["step"] == "Net Retained ARR"][0]
    assert subtotal["nrr"] > 100.0  # Demonstrating strong net expansion


def test_graduated_billing_brackets():
    engine = build_enterprise_saas_portfolio()

    # 1. Zero consumed units -> only base fee
    inv_zero = engine.compute_customer_invoice("CUST-001", "Acme", "Enterprise_API_Scale", 0)
    assert inv_zero.base_fee == 4500.0
    assert inv_zero.usage_charge == 0.0
    assert inv_zero.total_invoice_amount == 4500.0

    # 2. Within included quota (800,000 units <= 1,000,000)
    inv_included = engine.compute_customer_invoice("CUST-002", "Beta", "Enterprise_API_Scale", 800_000)
    assert inv_included.billable_usage_units == 0.0
    assert inv_included.total_invoice_amount == 4500.0

    # 3. Across Tier 1 and Tier 2:
    # Consumed: 7,000,000 units.
    # Included: 1,000,000 units -> Billable = 6,000,000 units.
    # Tier 1 capacity: 4,000,000 units @ $0.0018 = $7,200.00
    # Tier 2 remaining: 2,000,000 units @ $0.0012 = $2,400.00
    # Usage total = $7,200 + $2,400 = $9,600.00
    # Overage fee on units exceeding 2x included (4M excess @ 0.0018 * 0.25) = $1,800.00
    # Total invoice = $4,500 + $9,600 + $1,800 = $15,900.00
    inv_multi = engine.compute_customer_invoice("CUST-003", "Stripe_Scale", "Enterprise_API_Scale", 7_000_000)
    assert inv_multi.billable_usage_units == 6_000_000
    assert inv_multi.usage_charge == 9600.0
    assert inv_multi.overage_charge == 1800.0
    assert inv_multi.total_invoice_amount == 15900.0
    assert len(inv_multi.tier_breakdown) == 2


def test_invalid_billing_inputs():
    engine = build_enterprise_saas_portfolio()
    with pytest.raises(KeyError):
        engine.compute_customer_invoice("C1", "A", "NonExistentPlan", 500)

    with pytest.raises(ValueError):
        engine.compute_customer_invoice("C1", "A", "Enterprise_API_Scale", -10)
