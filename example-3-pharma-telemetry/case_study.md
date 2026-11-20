# Case Study: Pharmaceutical Cold-Chain IoT Routing & Mean Kinetic Temperature (MKT) Engine

**Author / Consultant:** Ashok  
**Engagement Type:** Independent IoT Systems & Thermodynamic Simulation Consultant  
**Domain:** Life Sciences / Clinical Logistics & Good Distribution Practice (GDP)  
**Deliverables:** Production Python routing & thermal decay simulator, pytest verification suite, interactive telemetry operations dashboard  

---

## 1. Project Overview
Temperature-sensitive biologics, mRNA therapeutics, and vaccines require uninterrupted storage within tight thermal envelopes (typically $2.0^\circ\text{C}$ to $8.0^\circ\text{C}$) throughout multi-stop inter-facility transit. During cross-dock transfers and ambient loading bay exposures, transient thermal shocks can compromise molecular efficacy without triggering simple arithmetic mean alarms.

For this engagement, I designed and implemented an automated **Cold-Chain IoT Telemetry & Routing Engine** that integrates great-circle GPS route interpolation, thermodynamic cooling rate simulation, and compliant **Mean Kinetic Temperature (MKT)** calculation compliant with USP <1079> and EU Good Distribution Practices (GDP).

---

## 2. The Challenge
1. **Misleading Arithmetic Averaging:** Standard logistics tracking tools rely on simple average temperatures over transit time, masking localized hot-spot exposures that accelerate active ingredient denaturation.
2. **Dock Dwell Blind-Spots:** Reefer transport units are routinely unplugged during pallet cross-docking, causing steep thermal spikes depending on ambient seasonal conditions and container insulation R-values.
3. **Regulatory Audit Readiness:** Clinical trial regulatory inspectors demand tamper-proof mathematical verification that excursion events did not compromise shelf-life stability before patient administration.

---

## 3. My Quantitative & Engine Approach

### A. Great-Circle Transit Interpolation & Newton's Thermal Decay
Transit routes between supply nodes (Frankfurt Depot $\rightarrow$ Mannheim Hub $\rightarrow$ Heidelberg Clinical Site $\rightarrow$ Stuttgart Hospital) are dynamically calculated using the **Haversine Distance Formulation**:
$$d = 2R \arcsin\left(\sqrt{\sin^2\left(\frac{\Delta \phi}{2}\right) + \cos(\phi_1)\cos(\phi_2)\sin^2\left(\frac{\Delta \lambda}{2}\right)}\right)$$
Along each leg, thermal ingress into the payload container is modeled using Newton's differential cooling equation adapted for active reefer power compensation:
$$\frac{dT}{dt} = -k_{\text{cooling}}\left(T_{\text{payload}} - T_{\text{eff}}\right)$$
where $T_{\text{eff}} = T_{\text{amb}}(1 - \eta_{\text{reefer}}) + T_{\text{target}}\eta_{\text{reefer}}$, capturing insulation conductivity ($k = 0.0042\text{ min}^{-1}$) and ambient temperature variations ($22^\circ\text{C} \text{ to } 28.5^\circ\text{C}$).

### B. USP <1079> Mean Kinetic Temperature Formulation
To quantify non-linear thermal degradation, the engine computes the Arrhenius-weighted Mean Kinetic Temperature:
$$T_{\text{MKT}} = \frac{\frac{\Delta H}{R}}{-\ln\left(\frac{1}{n} \sum_{i=1}^n \exp\left(-\frac{\Delta H}{R \cdot T_i}\right)\right)}$$
- $\Delta H = 83.144 \text{ kJ/mol}$ (Universal pharmaceutical activation energy for biological degradation)
- $R = 8.314472 \times 10^{-3} \text{ kJ/(mol}\cdot\text{K)}$
- $T_i$ = Absolute temperature in Kelvin of reading $i$

Because the Arrhenius function is strictly convex, $T_{\text{MKT}}$ systematically gives heavier weight to high-temperature spikes than simple arithmetic means, accurately reflecting kinetic protein degradation rates.

---

## 4. The Delivered Solution
- **Core Engine (`cold_chain_routing.py`):** Self-contained, robust Python module providing GPS coordinate tracking, step-wise thermodynamic modeling, and regulatory MKT computation.
- **Verification Suite (`test_routing.py`):** Pytest test suite asserting Haversine geodesic precision, Arrhenius thermodynamic convexity ($T_{\text{MKT}} \ge \mu_T$), and sensor battery drain monotonicity.
- **Interactive Telemetry Dashboard (`index.html`):** High-fidelity SVG visualization displaying:
  - An interactive thermal timeline contrasting ambient temperatures against the payload envelope ($2^\circ\text{C} - 8^\circ\text{C}$).
  - A schematic multi-stop GPS transit corridor diagram with cross-dock dwell indicators.
  - A formal USP <1079> compliance certification card.

---

## 5. Technical Stack
- **Languages & Frameworks:** Python 3.10+, Vanilla JavaScript (ES6+), HTML5 Canvas/SVG, Modern Dark CSS3
- **Testing & Quality Assurance:** Pytest, physical invariant testing, thermodynamic boundary verification
- **Scientific & Mathematical Algorithms:** Haversine great-circle navigation, Newton's law of cooling differential integration, Arrhenius Mean Kinetic Temperature (MKT)
