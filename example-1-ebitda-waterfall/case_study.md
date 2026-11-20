# Case Study: M&A Quality of Earnings (QoE) Engine & Monte Carlo EBITDA Risk Simulator

**Author / Consultant:** Ashok  
**Engagement Type:** Independent Quantitative Financial Systems & Algorithm Architecture  
**Domain:** Private Equity M&A Due Diligence / Corporate Finance  
**Deliverables:** Production Python engine, pytest validation suite, interactive executive browser dashboard  

---

## 1. Project Overview
During middle-market private equity acquisitions, investment committees face substantial valuation risks when relying solely on seller-prepared GAAP financials. In this engagement, I designed and implemented a proprietary **Quality of Earnings (QoE) Normalization Engine** paired with a **Stochastic Monte Carlo Downside Risk Simulator** to evaluate a $112M enterprise acquisition target in the enterprise B2B software sector.

The delivered system bridges reported LTM EBITDA ($8.20M) to a normalized pro-forma baseline ($10.20M) through an audit-backed adjustment waterfall, and simulates post-acquisition operating performance across 5,000 stochastic scenarios to quantify downside Value at Risk (VaR).

---

## 2. The Challenge
1. **Unsubstantiated Seller Add-Backs:** Sellers routinely aggregate non-recurring and discretionary expenses into add-backs without defensible audit trails or realization probabilities.
2. **Static Model Fragility:** Conventional spreadsheet models only model deterministic single-point scenarios (Base, Bull, Bear), failing to capture fat-tailed compound risks such as joint revenue shocks and margin compression.
3. **Executive Communication Gap:** Due diligence teams needed an immediate, high-fidelity interactive dashboard to stress-test seller claims live during partner IC meetings without altering core audit code.

---

## 3. My Quantitative & Engine Approach

### A. Normalized EBITDA Waterfall Mathematics
I built a deterministic normalization engine in Python that categorizes adjustments by audit defense tiers:
- **Non-Recurring Settlements:** Extinguished IP litigation (`+$650,000`) and one-off legacy ERP datacenter migration overlaps (`+$480,000`).
- **Owner Discretionary Compensation:** Normalizing founder compensation to the 75th percentile Radford market benchmark (`+$820,000`).
- **Pro-Forma Operational Synergies:** Contracted multi-tenant cloud reserved instances under master buyer pricing (`+$340,000`).
- **Accounting Deficiencies / Deductions:** ASC 606 customer implementation under-accruals correctly deducted (`-$290,000`).

Each adjustment is paired with a quantitative **Audit Confidence Score** ($c_i \in [0.0, 1.0]$) that drives dynamic haircut distributions during simulation.

### B. Monte Carlo Downside Risk Simulation
Rather than relying on static sensitivity tables, I implemented a 5,000-iteration stochastic engine:
1. **Revenue Trajectory Volatility:** Modeled using log-normal shocks:
   $$\tilde{R} = R_0 \cdot \exp\left(-\frac{\sigma^2}{2} + \sigma Z_1\right), \quad Z_1 \sim \mathcal{N}(0, 1)$$
2. **Operating Margin Contraction:** Modeled using a Gaussian shock distribution:
   $$\tilde{m} = m_0 + \mu_{\Delta m} + \sigma_{\Delta m} Z_2, \quad Z_2 \sim \mathcal{N}(0, 1)$$
3. **Confidence-Weighted S-Curve Realization:** Each adjustment realization haircut is sampled from a Beta distribution parameterized by its confidence score $c_i$:
   $$H_i \sim \text{Beta}\left(1 + 5c_i, \, 1 + 3(1 - c_i)\right)$$
4. **Downside Risk Metrics:**
   - **95% Value at Risk (VaR):** Maximum expected underperformance against pro-forma target at 95% confidence level.
   - **Conditional VaR (Expected Shortfall / CVaR):** Average expected outcome in the worst 5% of tail realizations.
   - **Hurdle Risk Probability:** Probability of post-deal EBITDA falling below the pre-acquisition reported baseline ($8.20M).

---

## 4. The Delivered Solution
- **Core Engine (`financial_engine.py`):** Fully typed, zero-dependency Python implementation utilizing clean dataclasses, modular enums, and reproducible random state generators.
- **Verification Suite (`test_engine.py`):** Pytest test suite enforcing reconciliation invariants, statistical stability, and boundary error handling.
- **Interactive Executive Dashboard (`index.html`):** Standalone zero-dependency HTML5/SVG application featuring:
  - An interactive, color-coded EBITDA bridge waterfall chart.
  - Live client-side re-sampling sliders for revenue volatility, margin contraction shocks, and synergy haircuts.
  - A dynamic SVG histogram displaying simulated density distributions with hurdle markers.

---

## 5. Technical Stack
- **Languages & Frameworks:** Python 3.10+, JavaScript (ES6+), HTML5 Canvas/SVG, CSS3 (Modern Dark Fintech Architecture)
- **Testing & Quality Assurance:** Pytest, static type annotations, mathematical invariance assertions
- **Algorithms:** Monte Carlo numerical simulation, Box-Muller transform, Beta/Normal distribution sampling, Value at Risk (VaR/CVaR) estimation
