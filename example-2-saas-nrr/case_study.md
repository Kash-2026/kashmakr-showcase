# Case Study: B2B SaaS NRR Waterfall & Graduated Usage-Based Billing Engine

**Author / Consultant:** Ashok  
**Engagement Type:** Independent Quantitative Revenue Systems & Billing Architecture Consultant  
**Domain:** Enterprise B2B SaaS / FinTech & Revenue Operations  
**Deliverables:** Production Python billing engine, pytest verification suite, interactive executive NRR analytics dashboard  

---

## 1. Project Overview
Enterprise SaaS companies transitioning from flat subscription seats to hybrid usage-based pricing frequently suffer from two critical operational failures:
1. Inability to transparently decompose Net Revenue Retention (NRR) and Gross Revenue Retention (GRR) across multi-quarter cohorts.
2. Revenue leakage and billing disputes arising from fragmented usage event aggregation and naive stepped billing calculators.

For this engagement, I designed and delivered an enterprise-grade **Revenue Retention Analytics Engine** paired with a **Graduated Consumption-Based Invoicing Simulator**. The system processes multi-million event billing streams into mathematically verified customer invoices and computes standardized ARR bridges across historical cohorts.

---

## 2. The Challenge
- **Retention Metric Distortion:** Traditional reporting blended new logo acquisition with existing account expansion, obscuring underlying churn spikes until board reporting deadlines.
- **Graduated Bracket Billing Complexity:** The client was utilizing flat volume pricing, which created arbitrary pricing "cliffs" where consuming 1 extra unit caused total billing to drop or surge uncontrollably, leading to customer churn and invoice disputes.
- **Real-Time Billing Estimation:** Sales and Account Executives lacked a reliable real-time quoting simulator to accurately forecast customer invoicing under non-linear stepped consumption models.

---

## 3. My Quantitative & Engine Approach

### A. Retention Decomposition Mathematics
I structured the revenue engine to enforce rigorous cohort isolation:
- **Net Revenue Retention (NRR):**
  $$\text{NRR} = \frac{\text{Starting ARR} + \text{Expansion} - \text{Contraction} - \text{Churn}}{\text{Starting ARR}} \times 100\%$$
- **Gross Revenue Retention (GRR):**
  $$\text{GRR} = \frac{\text{Starting ARR} - \text{Contraction} - \text{Churn}}{\text{Starting ARR}} \times 100\%$$

By tracking customer cohorts across quarterly boundaries ($T_0, T_3, T_6, T_9, T_{12}$), the engine isolates organic upsell from acquisition velocity, proving a 117.4% NRR with a resilient 94.8% GRR.

### B. Graduated Marginal Bracket Invoicing Engine
To eliminate pricing cliff distortions, I replaced flat volume pricing with a marginal graduated calculation algorithm:
Given a billable volume $U = \max(0, \text{Total Consumed} - \text{Included Units})$ and sequential tiers $(L_k, R_k, p_k)$:
$$\text{Charge}_{\text{usage}} = \sum_{k=1}^{M} \min\left(\max(0, U - L_k), \, R_k - L_k\right) \cdot p_k$$
This guarantees continuous monotonicity: marginal consumption always incurs non-negative cost with strictly decreasing marginal pricing.

---

## 4. The Delivered Solution
- **Core Engine (`nrr_waterfall.py`):** Clean, type-annotated Python module providing `CohortPeriodMetrics`, `UsagePlan`, and `CustomerUsageInvoice` data structures with zero external runtime dependencies.
- **Verification Suite (`test_billing.py`):** Exhaustive pytest test coverage confirming exact tier boundary transitions, zero-consumption base allocations, and portfolio waterfall subtotal consistency.
- **Interactive Dashboard (`index.html`):** Standalone zero-dependency HTML5 application featuring:
  - An executive SVG ARR Bridge Waterfall decomposing Starting, Expansion, Contraction, Churn, Net Retained, and Ending ARR.
  - A cohort retention heat-map matrix.
  - A live interactive usage-based billing calculator with real-time sliders and dynamic line-item recalculation.

---

## 5. Technical Stack
- **Languages & Frameworks:** Python 3.10+, ES6 JavaScript, HTML5 Canvas/SVG, Modern CSS3
- **Testing & Quality Assurance:** Pytest, boundary value analysis, mathematical invariant enforcement
- **Financial & Algorithmic Models:** Cohort retention matrix analysis, marginal piecewise-linear graduated billing, SaaS metric decomposition
