"""
B2B SaaS Net Revenue Retention (NRR) Waterfall & Usage-Based Billing Engine

Author: Ashok (Independent Financial Systems & Algorithmic Engineering Consultant)
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, List, Optional, Tuple


class TierType(Enum):
    GRADUATED = "GRADUATED"  # Marginal stepped pricing per bracket
    VOLUME = "VOLUME"        # Rate determined by total consumption tier


@dataclass
class PricingTier:
    name: str
    up_to_units: Optional[float]  # None indicates unbounded top tier
    unit_price: float             # Price per unit in this bracket


@dataclass
class UsagePlan:
    plan_name: str
    base_platform_fee: float
    included_units: float
    overage_multiplier: float
    tiers: List[PricingTier]
    tier_type: TierType = TierType.GRADUATED


@dataclass
class CustomerUsageInvoice:
    customer_id: str
    customer_name: str
    plan_name: str
    base_fee: float
    total_consumed_units: float
    billable_usage_units: float
    usage_charge: float
    overage_charge: float
    total_invoice_amount: float
    tier_breakdown: List[Dict[str, float]]


@dataclass
class CohortPeriodMetrics:
    cohort_period: str
    starting_arr: float
    expansion_arr: float
    contraction_arr: float
    churned_arr: float
    new_logo_arr: float

    @property
    def net_retained_arr(self) -> float:
        return self.starting_arr + self.expansion_arr - self.contraction_arr - self.churned_arr

    @property
    def ending_arr(self) -> float:
        return self.net_retained_arr + self.new_logo_arr

    @property
    def nrr_percentage(self) -> float:
        """Net Revenue Retention = (Starting + Expansion - Contraction - Churn) / Starting"""
        if self.starting_arr <= 0:
            return 0.0
        return (self.net_retained_arr / self.starting_arr) * 100.0

    @property
    def grr_percentage(self) -> float:
        """Gross Revenue Retention = (Starting - Contraction - Churn) / Starting"""
        if self.starting_arr <= 0:
            return 0.0
        return ((self.starting_arr - self.contraction_arr - self.churned_arr) / self.starting_arr) * 100.0


class SaaSRevenueAndBillingEngine:
    """
    Enterprise-grade engine for cohort retention analysis
    and graduated usage-based invoice calculation.
    """

    def __init__(self):
        self.cohorts: List[CohortPeriodMetrics] = []
        self.plans: Dict[str, UsagePlan] = {}

    def register_plan(self, plan: UsagePlan) -> None:
        self.plans[plan.plan_name] = plan

    def add_cohort_metric(self, metric: CohortPeriodMetrics) -> None:
        if metric.starting_arr < 0 or metric.expansion_arr < 0 or metric.contraction_arr < 0 or metric.churned_arr < 0:
            raise ValueError("ARR components must be non-negative")
        self.cohorts.append(metric)

    def calculate_nrr_waterfall(self) -> List[Dict[str, float]]:
        """
        Aggregates multiple reporting periods into an executive NRR bridge.
        """
        if not self.cohorts:
            return []

        tot_start = sum(c.starting_arr for c in self.cohorts)
        tot_exp = sum(c.expansion_arr for c in self.cohorts)
        tot_cont = sum(c.contraction_arr for c in self.cohorts)
        tot_churn = sum(c.churned_arr for c in self.cohorts)
        tot_new = sum(c.new_logo_arr for c in self.cohorts)

        net_retained = tot_start + tot_exp - tot_cont - tot_churn
        ending = net_retained + tot_new
        nrr = (net_retained / tot_start * 100.0) if tot_start > 0 else 0.0
        grr = ((tot_start - tot_cont - tot_churn) / tot_start * 100.0) if tot_start > 0 else 0.0

        return [
            {"step": "Starting ARR", "amount": tot_start, "type": "baseline"},
            {"step": "Expansion (+)", "amount": tot_exp, "type": "positive"},
            {"step": "Contraction (-)", "amount": -tot_cont, "type": "negative"},
            {"step": "Churn (-)", "amount": -tot_churn, "type": "negative"},
            {"step": "Net Retained ARR", "amount": net_retained, "type": "subtotal", "nrr": nrr, "grr": grr},
            {"step": "New Logos (+)", "amount": tot_new, "type": "positive"},
            {"step": "Ending ARR", "amount": ending, "type": "total"},
        ]

    def compute_customer_invoice(
        self,
        customer_id: str,
        customer_name: str,
        plan_name: str,
        total_consumed_units: float,
    ) -> CustomerUsageInvoice:
        """
        Calculates complex multi-bracket graduated usage charges.
        """
        if plan_name not in self.plans:
            raise KeyError(f"Plan '{plan_name}' not registered")
        if total_consumed_units < 0:
            raise ValueError("Consumed units cannot be negative")

        plan = self.plans[plan_name]
        billable_units = max(0.0, total_consumed_units - plan.included_units)
        
        tier_breakdown: List[Dict[str, float]] = []
        total_usage_charge = 0.0
        remaining_units = billable_units
        prev_limit = 0.0

        if plan.tier_type == TierType.GRADUATED:
            for tier in plan.tiers:
                if remaining_units <= 0:
                    break

                if tier.up_to_units is None:
                    # Top unbounded tier
                    units_in_tier = remaining_units
                else:
                    tier_capacity = tier.up_to_units - prev_limit
                    units_in_tier = min(remaining_units, tier_capacity)
                    prev_limit = tier.up_to_units

                tier_charge = units_in_tier * tier.unit_price
                total_usage_charge += tier_charge
                remaining_units -= units_in_tier

                tier_breakdown.append({
                    "tier_name": tier.name,
                    "units": units_in_tier,
                    "rate": tier.unit_price,
                    "charge": round(tier_charge, 2),
                })
        else:
            # Volume pricing
            applied_rate = plan.tiers[-1].unit_price
            for tier in plan.tiers:
                if tier.up_to_units is not None and billable_units <= tier.up_to_units:
                    applied_rate = tier.unit_price
                    break
            total_usage_charge = billable_units * applied_rate
            tier_breakdown.append({
                "tier_name": "Flat Volume Rate",
                "units": billable_units,
                "rate": applied_rate,
                "charge": round(total_usage_charge, 2),
            })

        overage_fee = 0.0
        if plan.overage_multiplier > 1.0 and billable_units > (plan.included_units * 2):
            excess = billable_units - (plan.included_units * 2)
            overage_fee = excess * (plan.tiers[0].unit_price * (plan.overage_multiplier - 1.0))

        total_amount = plan.base_platform_fee + total_usage_charge + overage_fee

        return CustomerUsageInvoice(
            customer_id=customer_id,
            customer_name=customer_name,
            plan_name=plan_name,
            base_fee=plan.base_platform_fee,
            total_consumed_units=total_consumed_units,
            billable_usage_units=billable_units,
            usage_charge=round(total_usage_charge, 2),
            overage_charge=round(overage_fee, 2),
            total_invoice_amount=round(total_amount, 2),
            tier_breakdown=tier_breakdown,
        )


def build_enterprise_saas_portfolio() -> SaaSRevenueAndBillingEngine:
    engine = SaaSRevenueAndBillingEngine()

    # Register Graduated API Data Processing Plan
    engine.register_plan(
        UsagePlan(
            plan_name="Enterprise_API_Scale",
            base_platform_fee=4500.0,
            included_units=1_000_000.0, # 1M API events included
            overage_multiplier=1.25,
            tiers=[
                PricingTier(name="Tier 1 (1M - 5M events)", up_to_units=4_000_000, unit_price=0.0018),
                PricingTier(name="Tier 2 (5M - 20M events)", up_to_units=19_000_000, unit_price=0.0012),
                PricingTier(name="Tier 3 (20M+ events Unbounded)", up_to_units=None, unit_price=0.0007),
            ],
            tier_type=TierType.GRADUATED,
        )
    )

    # 4 Sequential quarters of SaaS cohort data
    engine.add_cohort_metric(CohortPeriodMetrics("2024-Q1", starting_arr=12_400_000, expansion_arr=2_100_000, contraction_arr=450_000, churned_arr=320_000, new_logo_arr=1_800_000))
    engine.add_cohort_metric(CohortPeriodMetrics("2024-Q2", starting_arr=15_530_000, expansion_arr=2_650_000, contraction_arr=510_000, churned_arr=390_000, new_logo_arr=2_200_000))
    engine.add_cohort_metric(CohortPeriodMetrics("2024-Q3", starting_arr=19_480_000, expansion_arr=3_400_000, contraction_arr=620_000, churned_arr=410_000, new_logo_arr=2_650_000))
    engine.add_cohort_metric(CohortPeriodMetrics("2024-Q4", starting_arr=24_500_000, expansion_arr=4_150_000, contraction_arr=730_000, churned_arr=490_000, new_logo_arr=3_100_000))

    return engine
