"""
M&A Due Diligence & Quality of Earnings (QoE) Financial Engine
Quantitative Normalization & Monte Carlo Risk Simulator

Author: Ashok (Independent Financial Systems & Algorithmic Engineering Consultant)
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, List, Optional, Tuple
import math
import random


class AdjustmentType(Enum):
    ADD_BACK = "ADD_BACK"       # Increases Adjusted EBITDA
    DEDUCTION = "DEDUCTION"     # Decreases Adjusted EBITDA


class AdjustmentCategory(Enum):
    NON_RECURRING = "Non-Recurring Item"
    OWNER_DISCRETIONARY = "Owner Discretionary / Excess Compensation"
    PRO_FORMA_RUN_RATE = "Pro-Forma Run-Rate Synergy"
    ACCOUNTING_ALIGNMENT = "GAAP / ASC 606 Alignment"
    WORKING_CAPITAL_NORMALIZATION = "Working Capital Normalization"


@dataclass
class EBITDAAdjustment:
    name: str
    amount: float
    adj_type: AdjustmentType
    category: AdjustmentCategory
    confidence_score: float  # 0.0 to 1.0 (Audit / Diligence confidence)
    description: str

    @property
    def net_impact(self) -> float:
        return self.amount if self.adj_type == AdjustmentType.ADD_BACK else -self.amount


@dataclass
class QualityOfEarningsReport:
    reported_revenue: float
    reported_ebitda: float
    adjustments: List[EBITDAAdjustment]
    adjusted_ebitda: float
    bridge_waterfall: List[Dict[str, float]]
    ebitda_margin_reported: float
    ebitda_margin_adjusted: float


@dataclass
class MonteCarloSimulationResult:
    iterations: int
    mean_ebitda: float
    median_ebitda: float
    std_dev: float
    p10: float
    p25: float
    p50: float
    p75: float
    p90: float
    var_95: float          # Value at Risk at 95% confidence
    cvar_95: float         # Conditional VaR (Expected Shortfall)
    loss_probability: float # Probability of EBITDA falling below hurdle
    distribution_bins: List[Tuple[float, float, int]]


class DueDiligenceEngine:
    """
    Core quantitative engine for M&A Quality of Earnings analysis
    and stochastic deal downside risk evaluation.
    """

    def __init__(self, reported_revenue: float, reported_ebitda: float):
        if reported_revenue <= 0:
            raise ValueError("Reported revenue must be positive")
        self.reported_revenue = float(reported_revenue)
        self.reported_ebitda = float(reported_ebitda)
        self.adjustments: List[EBITDAAdjustment] = []

    def add_adjustment(
        self,
        name: str,
        amount: float,
        adj_type: AdjustmentType,
        category: AdjustmentCategory,
        confidence_score: float,
        description: str,
    ) -> None:
        if amount < 0:
            raise ValueError("Adjustment amount must be non-negative (use adj_type for sign)")
        if not (0.0 <= confidence_score <= 1.0):
            raise ValueError("Confidence score must be between 0.0 and 1.0")

        self.adjustments.append(
            EBITDAAdjustment(
                name=name,
                amount=amount,
                adj_type=adj_type,
                category=category,
                confidence_score=confidence_score,
                description=description,
            )
        )

    def compute_quality_of_earnings(self) -> QualityOfEarningsReport:
        """
        Reconciles Reported EBITDA to Adjusted EBITDA via step-by-step waterfall.
        """
        current_cumulative = self.reported_ebitda
        waterfall = [
            {"step": "Reported EBITDA", "delta": self.reported_ebitda, "cumulative": current_cumulative}
        ]

        total_net_adjustments = 0.0
        for adj in self.adjustments:
            impact = adj.net_impact
            current_cumulative += impact
            total_net_adjustments += impact
            waterfall.append({
                "step": adj.name,
                "delta": impact,
                "cumulative": current_cumulative
            })

        adjusted_ebitda = self.reported_ebitda + total_net_adjustments
        waterfall.append({
            "step": "Adjusted EBITDA",
            "delta": 0.0,
            "cumulative": adjusted_ebitda
        })

        return QualityOfEarningsReport(
            reported_revenue=self.reported_revenue,
            reported_ebitda=self.reported_ebitda,
            adjustments=list(self.adjustments),
            adjusted_ebitda=adjusted_ebitda,
            bridge_waterfall=waterfall,
            ebitda_margin_reported=self.reported_ebitda / self.reported_revenue,
            ebitda_margin_adjusted=adjusted_ebitda / self.reported_revenue,
        )

    def run_monte_carlo_risk_simulation(
        self,
        iterations: int = 5000,
        revenue_volatility: float = 0.08,
        margin_shock_mean: float = -0.015,
        margin_shock_std: float = 0.025,
        synergy_haircut_alpha: float = 2.0,
        synergy_haircut_beta: float = 2.0,
        hurdle_ebitda: Optional[float] = None,
        seed: Optional[int] = 42,
    ) -> MonteCarloSimulationResult:
        """
        Stochastically simulates post-acquisition pro-forma EBITDA across thousands
        of simulated deal scenarios accounting for:
          1. Base business revenue shocks (Geometric Brownian drift/volatility)
          2. Margin degradation/inflation risks
          3. S-curve realization haircuts on add-backs based on confidence ratings
        """
        if iterations < 100:
            raise ValueError("Iterations must be at least 100")

        rng = random.Random(seed)
        qoe = self.compute_quality_of_earnings()
        baseline_adjusted = qoe.adjusted_ebitda
        target_hurdle = hurdle_ebitda if hurdle_ebitda is not None else qoe.reported_ebitda

        simulated_ebitdas: List[float] = []

        for _ in range(iterations):
            # 1. Revenue Shock
            rev_shock = rng.gauss(0.0, revenue_volatility)
            sim_rev = self.reported_revenue * (1.0 + rev_shock)

            # 2. Operating margin shock
            margin_shock = rng.gauss(margin_shock_mean, margin_shock_std)
            sim_base_ebitda = sim_rev * (qoe.ebitda_margin_reported + margin_shock)

            # 3. Adjustment realization haircuts based on confidence scores
            sim_adj_impact = 0.0
            for adj in self.adjustments:
                # Higher confidence score -> tighter realization band around 100%
                haircut = rng.betavariate(
                    alpha=1.0 + adj.confidence_score * 5.0,
                    beta=1.0 + (1.0 - adj.confidence_score) * 3.0,
                )
                sim_adj_impact += adj.net_impact * haircut

            sim_total = sim_base_ebitda + sim_adj_impact
            simulated_ebitdas.append(sim_total)

        simulated_ebitdas.sort()
        n = len(simulated_ebitdas)

        mean_val = sum(simulated_ebitdas) / n
        median_val = simulated_ebitdas[n // 2]
        variance = sum((x - mean_val) ** 2 for x in simulated_ebitdas) / (n - 1)
        std_dev = math.sqrt(variance)

        def percentile(p: float) -> float:
            idx = int(p * n)
            return simulated_ebitdas[min(idx, n - 1)]

        p10 = percentile(0.10)
        p25 = percentile(0.25)
        p50 = percentile(0.50)
        p75 = percentile(0.75)
        p90 = percentile(0.90)

        # 95% Value at Risk (Relative to Baseline Adjusted EBITDA)
        p05 = percentile(0.05)
        var_95 = max(0.0, baseline_adjusted - p05)

        # Expected Shortfall (CVaR at 95%)
        tail_5 = [x for x in simulated_ebitdas if x <= p05]
        tail_avg = sum(tail_5) / len(tail_5) if tail_5 else p05
        cvar_95 = max(0.0, baseline_adjusted - tail_avg)

        # Loss / Underperformance probability against hurdle
        below_hurdle = sum(1 for x in simulated_ebitdas if x < target_hurdle)
        loss_prob = below_hurdle / n

        # Construct 20 histogram bins
        min_v = simulated_ebitdas[0]
        max_v = simulated_ebitdas[-1]
        bin_width = (max_v - min_v) / 20 if max_v > min_v else 1.0
        bins: List[Tuple[float, float, int]] = []
        cur_bin_start = min_v
        for b_idx in range(20):
            cur_bin_end = cur_bin_start + bin_width
            count = sum(1 for x in simulated_ebitdas if (cur_bin_start <= x < cur_bin_end) or (b_idx == 19 and x >= cur_bin_start))
            bins.append((round(cur_bin_start, 2), round(cur_bin_end, 2), count))
            cur_bin_start = cur_bin_end

        return MonteCarloSimulationResult(
            iterations=iterations,
            mean_ebitda=round(mean_val, 2),
            median_ebitda=round(median_val, 2),
            std_dev=round(std_dev, 2),
            p10=round(p10, 2),
            p25=round(p25, 2),
            p50=round(p50, 2),
            p75=round(p75, 2),
            p90=round(p90, 2),
            var_95=round(var_95, 2),
            cvar_95=round(cvar_95, 2),
            loss_probability=round(loss_prob, 4),
            distribution_bins=bins,
        )


def build_sample_deal() -> DueDiligenceEngine:
    """
    Realistic sample middle-market B2B software acquisition deal.
    Reported Revenue: $42,500,000 | Reported EBITDA: $8,200,000
    """
    engine = DueDiligenceEngine(reported_revenue=42_500_000, reported_ebitda=8_200_000)

    # 1. Non-recurring legal dispute settlement
    engine.add_adjustment(
        name="Patent Litigation Settlement (One-Off)",
        amount=650_000,
        adj_type=AdjustmentType.ADD_BACK,
        category=AdjustmentCategory.NON_RECURRING,
        confidence_score=0.95,
        description="Resolved intellectual property litigation with final binding release.",
    )

    # 2. Executive compensation excess above fair market benchmark
    engine.add_adjustment(
        name="Owner/Founder Discretionary Compensation",
        amount=820_000,
        adj_type=AdjustmentType.ADD_BACK,
        category=AdjustmentCategory.OWNER_DISCRETIONARY,
        confidence_score=0.90,
        description="Normalizing executive pay to 75th percentile Radford market rate.",
    )

    # 3. Enterprise ERP implementation migration expense
    engine.add_adjustment(
        name="Legacy ERP Cloud Migration Duplicate Run-Rate",
        amount=480_000,
        adj_type=AdjustmentType.ADD_BACK,
        category=AdjustmentCategory.NON_RECURRING,
        confidence_score=0.88,
        description="Dual datacenter and legacy license duplicate costs extinguished Q3.",
    )

    # 4. Pro-forma run-rate hosting infrastructure consolidation
    engine.add_adjustment(
        name="AWS Multi-Tenant Reserved Capacity Savings",
        amount=340_000,
        adj_type=AdjustmentType.ADD_BACK,
        category=AdjustmentCategory.PRO_FORMA_RUN_RATE,
        confidence_score=0.75,
        description="Committed multi-year reserved instances negotiated under acquirer master agreement.",
    )

    # 5. ASC 606 deferred implementation cost amortization correction
    engine.add_adjustment(
        name="ASC 606 Professional Services Margin Normalization",
        amount=290_000,
        adj_type=AdjustmentType.DEDUCTION,
        category=AdjustmentCategory.ACCOUNTING_ALIGNMENT,
        confidence_score=0.92,
        description="Reclassifying under-accrued custom customer implementation labor into COGS.",
    )

    return engine
