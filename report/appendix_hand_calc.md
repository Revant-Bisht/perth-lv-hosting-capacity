# Project Goal
_Simulate a realistic Perth low-voltage (LV) street with approx. 55 houses (over 900 nodes) to see how much rooftop solar it can handle/host before voltages breach Australian limits (and what is the best way to fix it)._

View `README.md` for full project scope, assumptions, and reproduction instructions.

---

# Appendix A: Hand Load-Flow Validation (3-Bus LV Benchmark)

## A.1 Purpose & Network Topology

Before modelling the full 55-customer, 906-bus IEEE European LV Test Feeder in `pandapower`, a simplified 3-bus radial LV feeder is solved analytically by hand. This benchmark serves as a unit test to verify that `pandapower` transformer tap ratios, per-unit voltage bases, line impedances, and generator sign conventions match first-principles power-system theory within $<1\%$.

### Simplified Power-Flow Diagram

```text
 22 kV Grid        Transformer         Bus 1           Seg 1 (150 m)          Bus 2           Seg 2 (200 m)          Bus 3
(Slack, 1.0 pu)  22/0.415 kV Dyn11  (LV Busbar)       95 mm² Al XLPE       (~25–30 homes)    95 mm² Al XLPE       (~25–30 homes)
     ○ ──────────────[  T1  ]───────────●──────────────────[ z1 ]───────────────●──────────────────[ z2 ]───────────────●
                     400 kVA                                                    │                                       │
                  vk=4%, vkr=1%                                                 ▼ S2                                    ▼ S3
                                                                     Case A: +60 kW, +15 kVAR                Case A: +60 kW, +15 kVAR
                                                                     Case B: -70 kW,   0 kVAR                Case B: -70 kW,   0 kVAR
```

<p align="center">
  <img src="../figures/diagrams/sld_3bus_street.jpeg" alt="Hand-drawn single-line diagram of the 3-bus LV benchmark feeder" width="720">
  <br>
  <em>Figure A.1: Single-line diagram of the 3-bus LV benchmark (per-unit model, S<sub>base</sub> = 400 kVA, V<sub>base,LV</sub> = 400 V).</em>
</p>

### Network Parameters & Engineering Rationale

All model parameters are grounded in Western Australian utility practice and international standards. All voltages and currents throughout this appendix are **RMS phasors**. Load and generation magnitudes for Cases A–C are **synthetic, illustrative snapshots** chosen to test both voltage sag and reverse-power voltage rise on a typical ~50–60 house street; they are replaced by empirical 30-minute load and Perth solar profiles in the full feeder study.

| Element | Parameter | Rationale & Source |
|---|---|---|
| **HV Grid (Slack)** | $22\text{ kV}$ line-to-line, held at $1.00\angle 0^\circ\text{ pu}$ | Standard Western Power suburban HV distribution voltage [1]. Modelled as a stiff source (upstream impedance neglected) to isolate LV feeder behaviour. |
| **Transformer (T1)** | $22 / 0.415\text{ kV}$ (Dyn11), $400\text{ kVA}$, $v_k = 4\%$, $v_{kr} = 1\%$ | $400\text{ kVA}$ is a modelling choice: it suits a street of ~50–60 homes and gives a clean power base. Western Power's *Distribution Design Catalogue* lists $315\text{ kVA}$ rather than $400\text{ kVA}$ [10], but on the full feeder the smaller size changes the peak voltage by only about $0.3\text{ V}$. $v_k$ (short-circuit impedance voltage, equal to $\lvert Z_T \rvert$ in %) has a $4\%$ standard minimum for $25\text{--}630\text{ kVA}$ units per IEC 60076-5 [2]. $v_{kr} = 1\%$ is an assumed typical full-load copper resistance ($R_T$ in %), giving reactance $v_{kx} = \sqrt{v_k^2 - v_{kr}^2} = \sqrt{4^2 - 1^2} = 3.873\%$ from the impedance triangle $\lvert Z \rvert^2 = R^2 + X^2$. No-load core loss ($P_{\text{fe}}$) and magnetising current ($I_0$) are neglected (series-impedance model only). The $415\text{ V}$ secondary reflects WA's legacy $240/415\text{ V}$ nominal supply [1]. |
| **LV Cable** | $95\text{ mm}^2$ Al XLPE, $R = 0.32\ \Omega/\text{km}$, $X = 0.07\ \Omega/\text{km}$, $I_{\max} \approx 230\text{ A}$ | Illustrative underground LV mains size. Western Power now specifies $240\text{ mm}^2$ Al XLPE for new LV feeders ($120\text{ mm}^2$ only for short spurs) [11], but the smaller cable is kept because this benchmark only tests the solver, and its higher resistance makes the voltage changes easier to see. $R = 0.32\ \Omega/\text{km}$ matches the Olex $95\text{ mm}^2$ Al XLPE datasheet's maximum DC resistance at $20^\circ\text{C}$ (noting the datasheet lists $0.392\ \Omega/\text{km}$ AC resistance) [3]. $X = 0.07\ \Omega/\text{km}$ is an **assumed typical value** (the datasheet lists $0.087\ \Omega/\text{km}$ trefoil / $0.102\ \Omega/\text{km}$ flat), giving an assumed resistive ratio of $R/X \approx 4.6$. $I_{\max} \approx 230\text{ A}$ is an **assumed nominal continuous thermal rating** sitting within the datasheet's buried three-phase range ($243\text{ A}$ buried direct; $190\text{--}214\text{ A}$ in ducts, rated to keep XLPE insulation below $90^\circ\text{C}$ per AS/NZS 3008.1.1 [4]; the 2025 edition, Table 3.13, lists the same values). |
| **Feeder Lengths** | Seg 1: $150\text{ m}$ (Bus 1 $\rightarrow$ 2); Seg 2: $200\text{ m}$ (Bus 2 $\rightarrow$ 3) | Order-of-magnitude realistic $350\text{ m}$ suburban street run; exact segment split is arbitrary for solver validation. |
| **Case A (Evening Peak)** | Bus 2 & Bus 3: $+60\text{ kW} + j15\text{ kVAR}$ each | Synthetic assumption: while individual WA residential connections are capped at $63\text{ A}$ single-phase ($240\text{ V}$, $\approx 15.1\text{ kVA}$) or $32\text{ A}$ three-phase ($415\text{ V}$, $\approx 23\text{ kVA}$) [5], neighbours do not peak simultaneously. Assuming an illustrative After-Diversity Maximum Demand (ADMD) of $\approx 2\text{ kW}$/home across ~30 homes/bus gives $60\text{ kW}$/bus. Adding $15\text{ kVAR}$ yields an assumed typical residential power factor of $\text{PF} \approx 0.97$ lagging (reflecting air-conditioning compressors and refrigeration motors). |
| **Case B (Midday PV)** | Bus 2 & Bus 3: $-70\text{ kW} + j0\text{ kVAR}$ each | Synthetic assumption: $41\%$ of homes in WA's main electricity grid (SWIS) have rooftop solar [6], often reaching ~50% on suburban streets (~15 solar homes/bus). Under Western Power's $5\text{ kW}$ net per-site residential export limit (with a retailer off-take agreement; $1.5\text{ kW}$ static fallback otherwise) [7], assuming $\approx 4.7\text{ kW}$ net midday export per solar home ($5\text{ kW}$ minus ~0.3 kW standby load) gives $70\text{ kW}$ reverse flow per bus at unity power factor ($0\text{ kVAR}$, prior to Volt-VAr control). |
| **Case C (Volt-VAr)** | Bus 2 & Bus 3: $-70\text{ kW} + j30\text{ kVAR}$ each | Sensitivity check: under AS/NZS 4777.2:2020 Volt-VAr curves [8] (Western Power's Australia B profile [7]), $5\text{ kVA}$ inverters absorb reactive power up to $40\%$ of rated VA ($2.0\text{ kVAR}$ each) as voltage rises toward $255\text{ V}$. Modelling a simplified fixed snapshot of $2.0\text{ kVAR}$ absorbed across 15 inverters/bus gives $+30\text{ kVAR}$/bus *(assumes inverter apparent-power headroom; in practice, a $5\text{ kVA}$ inverter absorbing $2.0\text{ kVAR}$ would slightly curtail real power export to stay within its VA rating)*. |
| **Modelling Scope** | Balanced 3-phase, per-phase equivalent; load sign convention | Power consumed is positive ($P > 0$); exported PV power is negative ($P < 0$). |

---

## A.2 Per-Unit System & Component Conversions

### System Bases & Winding Configuration

Standard Australian $22\text{ kV}/415\text{ V}$ distribution transformers use a **Dyn11** winding configuration: **Delta ($\Delta$)** on the $22\text{ kV}$ HV primary and **grounded Wye (Y)** on the $415\text{ V}$ LV secondary (providing the neutral conductor for single-phase residential loads). In balanced per-unit analysis, the circuit reduces to a single per-phase (Wye-equivalent) model, and the $30^\circ$ Dyn11 phase shift cancels out in bus voltage magnitudes.

We choose $S_{\text{base}} = 400\text{ kVA}$ (3-phase, matching T1) and $V_{\text{base,LV}} = 400\text{ V}$ line-to-line ($22\text{ kV}$ on the HV side). Choosing $400\text{ V}$ rather than $415\text{ V}$ aligns with the nominal Australian/IEC LV standard ($230/400\text{ V}$), matches `pandapower`'s `vn_kv = 0.4` LV bus base, and makes the legacy $415\text{ V}$ transformer tap explicitly visible as an off-nominal source voltage ($1.0375\text{ pu}$).

| Base Quantity | Formula | LV Value |
|---|---|---|
| Three-phase power ($S_{\text{base}}$) | Chosen | $400\text{ kVA}$ |
| Line-to-line voltage ($V_{\text{base,LV}}$) | Chosen | $400\text{ V}$ |
| Phase-to-neutral voltage ($V_{\text{ph,base}}$) | $V_{\text{base,LV}} / \sqrt{3}$ | $230.94\text{ V}$ |
| Impedance ($Z_{\text{base}}$) | $V_{\text{base,LV}}^2 / S_{\text{base}}$ | $400^2 / 400{,}000 = 0.400\ \Omega$ |
| Current ($I_{\text{base}}$) | $S_{\text{base}} / (\sqrt{3} \cdot V_{\text{base,LV}})$ | $400{,}000 / (\sqrt{3} \times 400) = 577.35\text{ A}$ |

### Per-Unit Component Values

1. **Cable Impedances** ($z_{\text{pu}} = Z_{\Omega} / Z_{\text{base}}$, recalling $R = 0.32\ \Omega/\text{km}$ and $X = 0.07\ \Omega/\text{km}$):
   * **Segment 1 ($0.15\text{ km}$):** $Z_1 = 0.15 \times (0.32 + j0.07) = 0.048 + j0.0105\ \Omega \implies z_{1,\text{pu}} = \mathbf{0.1200 + j0.02625\text{ pu}}$
   * **Segment 2 ($0.20\text{ km}$):** $Z_2 = 0.20 \times (0.32 + j0.07) = 0.064 + j0.0140\ \Omega \implies z_{2,\text{pu}} = \mathbf{0.1600 + j0.03500\text{ pu}}$

2. **Transformer Impedance** (base-change from nameplate $0.415\text{ kV}$ to system $0.400\text{ kV}$):
   $$z_{T,\text{pu}} = z_{\text{old}} \left(\frac{V_{\text{old}}}{V_{\text{new}}}\right)^2 \left(\frac{S_{\text{new}}}{S_{\text{old}}}\right) = (0.010 + j0.03873)\left(\frac{0.415}{0.400}\right)^2 (1) = \mathbf{0.01076 + j0.04169\text{ pu}}$$

3. **LV Equivalent No-Load Source Voltage ($V_{\text{src,pu}}$):**
   Not a base value; it is a per-unit source voltage seen behind $z_{T,\text{pu}}$ on the LV side. With the HV grid at $1.00\text{ pu}$ ($22\text{ kV}$), the $22 / 0.415\text{ kV}$ turns ratio delivers $415\text{ V}$ onto our $400\text{ V}$ base:
   $$V_{\text{src,pu}} = \frac{415}{400}\angle 0^\circ = \mathbf{1.0375\angle 0^\circ\text{ pu}} \quad (239.60\text{ V phase})$$

4. **Per-Unit Bus Loads** ($S_{k,\text{pu}} = S_{k,\text{kVA}} / 400\text{ kVA}$):
   * **Case A:** $S_{2,\text{pu}} = S_{3,\text{pu}} = \mathbf{0.150 + j0.0375\text{ pu}}$
   * **Case B:** $S_{2,\text{pu}} = S_{3,\text{pu}} = \mathbf{-0.175 + j0\text{ pu}}$
   * **Case C:** $S_{2,\text{pu}} = S_{3,\text{pu}} = \mathbf{-0.175 + j0.075\text{ pu}}$

5. **Statutory Voltage Limits (AS 61000.3.100 [9]):**
   Statutory limits are defined on a $230\text{ V}$ nominal phase voltage ($+10\% / -6\%$), whereas the chosen $400\text{ V}$ line base yields $V_{\text{ph,base}} = 230.94\text{ V}$. Rather than adopting a non-standard line base ($230\sqrt{3} = 398.37\text{ V}$), which would break direct per-unit comparison with `pandapower`, compliance is checked directly in **volts**:
   * **Upper limit:** $253.0\text{ V}$ ($1.0955\text{ pu}$ on $230.94\text{ V}$ base; note that $1.10\text{ pu} = 254.0\text{ V}$ already breaches $253.0\text{ V}$).
   * **Lower limit:** $216.2\text{ V}$ ($0.9362\text{ pu}$).

---

## A.3 Analytical Methods & Approximations

### 1. Linearised Voltage-Drop Approximation (_distribution line sanity check_)

Current flowing along a distribution cable causes a voltage drop across the cable's series impedance ($Z = R + jX$). Let us define the magnitude voltage drop between the sending end ($V_s$) and receiving end ($V_r$) as:

$$\Delta V = \lvert V_{\text{sending}} \rvert - \lvert V_{\text{receiving}} \rvert = \lvert V_s \rvert - \lvert V_r \rvert$$

Using RMS phasors in per-unit, complex power at the receiving bus is $S = P + jQ = V_r I^*$. Taking the complex conjugate of both sides (using $(V_r I^*)^* = V_r^* I$) isolates the current phasor:

$$S^* = V_r^* I \implies I = \frac{S^*}{V_r^*} = \left(\frac{S}{V_r}\right)^* = \frac{P - jQ}{V_r^*}$$

Applying Ohm's Law across the line impedance $Z = R + jX$ gives the exact phasor voltage drop:

$$V_s - V_r = Z I = (R + jX)\left(\frac{P - jQ}{V_r^*}\right)$$

Taking $V_r$ as the local reference phasor ($V_r = V_r^* = \lvert V_r \rvert\angle 0^\circ$):

$$V_s - V_r = \frac{(RP + XQ) + j(XP - RQ)}{\lvert V_r \rvert}$$

Across <u>short</u> LV cables, the voltage angle shift between buses is only a few degrees ($\le 3.1^\circ$ across all solved cases here), so the imaginary term contributes negligibly to the voltage magnitude. Hence, dropping the imaginary component yields a **simple linearised approximation for the voltage drop along a distribution line**:

$$\Delta V \approx \frac{R \cdot P + X \cdot Q}{\lvert V \rvert}$$

This approximation shows why reverse power flow ($P < 0$) causes voltage rise ($\Delta V < 0$), and why $P$ dominates over $Q$ on resistive LV cables ($R \gg X$).

### 2. Backward/Forward Sweep (Exact Steady-State Iterative Solution)

**Backward/Forward Sweep (BFS)** is a <u>steady-state</u> AC load-flow method used for radial distribution feeders. In short, each pass sweeps *backward* from the end of the street to sum load currents (via KCL), then sweeps *forward* from the transformer to update bus voltages (via KVL), repeating until the voltages stop changing.

*Connection to `pandapower`:* Open-source solvers like `pandapower` use **Newton-Raphson (NR)** by default because transmission networks can contain loops/meshes that require matrix Jacobian inversion. On a radial feeder, BFS solves the exact same steady-state AC power-flow equations and converges (theoretically) to the **identical solution** as `pandapower`'s NR solver. Thus, it is ideal for hand calculations and verification.

*Notation:* Subscript $k \in \{1, 2, 3\}$ denotes the bus index, subscript $\text{pu}$ denotes per-unit quantities, and superscript $(m)$ denotes the iteration (pass) number.

1. **Initialise ($m = 0$):** Set $V_{1,\text{pu}}^{(0)} = V_{2,\text{pu}}^{(0)} = V_{3,\text{pu}}^{(0)} = V_{\text{src,pu}} = 1.0375\angle 0^\circ\text{ pu}$.
2. **Backward Sweep (Currents):** Using the previous pass's voltages, compute load currents $I_{k,\text{pu}}^{(m)} = \left(S_{k,\text{pu}} / V_{k,\text{pu}}^{(m-1)}\right)^*$ and sum toward the source:
   $$I_{\text{seg2,pu}}^{(m)} = I_{3,\text{pu}}^{(m)}, \qquad I_{\text{seg1,pu}}^{(m)} = I_{2,\text{pu}}^{(m)} + I_{3,\text{pu}}^{(m)}$$
3. **Forward Sweep (Voltages):** Update bus voltages outward from $V_{\text{src,pu}}$:
   $$V_{1,\text{pu}}^{(m)} = V_{\text{src,pu}} - z_{T,\text{pu}} I_{\text{seg1,pu}}^{(m)}, \qquad V_{2,\text{pu}}^{(m)} = V_{1,\text{pu}}^{(m)} - z_{1,\text{pu}} I_{\text{seg1,pu}}^{(m)}, \qquad V_{3,\text{pu}}^{(m)} = V_{2,\text{pu}}^{(m)} - z_{2,\text{pu}} I_{\text{seg2,pu}}^{(m)}$$
4. **Convergence Check:** Repeat until $\max_k \left\lvert \lvert V_{k,\text{pu}}^{(m)} \rvert - \lvert V_{k,\text{pu}}^{(m-1)} \rvert \right\rvert < 10^{-4}\text{ pu}$ (i.e., when the maximum bus voltage change between passes falls below $0.01\%$ of base voltage).

---

## A.4 Case A: Evening Peak Demand

*Assumptions recap:* Bus 2 and Bus 3 each consume $60\text{ kW} + j15\text{ kVAR}$ ($S_{2,\text{pu}} = S_{3,\text{pu}} = 0.150 + j0.0375\text{ pu}$).

### Quick Linearised Estimate

Working outward from $V_{\text{src,pu}} = 1.0375\text{ pu}$ (transformer and Segment 1 carry both loads: $P = 0.30, Q = 0.075$; Segment 2 carries Bus 3 only: $P = 0.15, Q = 0.0375$):

| Element | Carries $(P, Q)$ pu | $\Delta V = (RP + XQ)/\lvert V \rvert$ | Downstream Voltage (pu / V) |
|---|---|---|---|
| Transformer ($z_{T,\text{pu}}$) | $(0.30, 0.075)$ | $(0.01076\cdot 0.30 + 0.04169\cdot 0.075)/1.0375 = 0.0061$ | $V_1 \approx 1.0314\text{ pu}$ ($238.2\text{ V}$) |
| Segment 1 ($z_{1,\text{pu}}$) | $(0.30, 0.075)$ | $(0.1200\cdot 0.30 + 0.02625\cdot 0.075)/1.0314 = 0.0368$ | $V_2 \approx 0.9946\text{ pu}$ ($229.7\text{ V}$) |
| Segment 2 ($z_{2,\text{pu}}$) | $(0.15, 0.0375)$ | $(0.1600\cdot 0.15 + 0.0350\cdot 0.0375)/0.9946 = 0.0255$ | $V_3 \approx 0.9691\text{ pu}$ ($223.8\text{ V}$) |

### Backward/Forward Sweep (Worked Iteration 1 & Convergence)

* **Backward ($m = 1$, using $V_{k,\text{pu}}^{(0)} = 1.0375\angle 0^\circ$):**
  $$I_{2,\text{pu}}^{(1)} = I_{3,\text{pu}}^{(1)} = \left(\frac{0.150 + j0.0375}{1.0375}\right)^* = 0.14458 - j0.03614\text{ pu}$$
  $$I_{\text{seg1,pu}}^{(1)} = I_{2,\text{pu}}^{(1)} + I_{3,\text{pu}}^{(1)} = 0.28916 - j0.07229\text{ pu}$$
* **Forward ($m = 1$):**
  $$V_{1,\text{pu}}^{(1)} = 1.0375 - (0.01076 + j0.04169)(0.28916 - j0.07229) = 1.03137 - j0.01128 \implies \lvert V_{1,\text{pu}}^{(1)} \rvert = 1.0314\text{ pu}$$
  $$V_{2,\text{pu}}^{(1)} = V_{1,\text{pu}}^{(1)} - (0.1200 + j0.02625)(0.28916 - j0.07229) = 0.99477 - j0.01020 \implies \lvert V_{2,\text{pu}}^{(1)} \rvert = 0.9948\text{ pu}$$
  $$V_{3,\text{pu}}^{(1)} = V_{2,\text{pu}}^{(1)} - (0.1600 + j0.03500)(0.14458 - j0.03614) = 0.97037 - j0.00948 \implies \lvert V_{3,\text{pu}}^{(1)} \rvert = 0.9704\text{ pu}$$

Iterating to convergence (tolerance $< 10^{-4}\text{ pu}$ reached by **iteration 4**; verified out to 8 iterations) yields **$V_1 = 1.0310\text{ pu}$ ($238.1\text{ V}$)**, **$V_2 = 0.9922\text{ pu}$ ($229.1\text{ V}$)**, and **$V_3 = 0.9660\text{ pu}$ ($223.1\text{ V}$)**. At the converged voltages, $\lvert I_{\text{seg1,pu}} \rvert = \lvert I_{2,\text{pu}} + I_{3,\text{pu}} \rvert = 0.3159\text{ pu}$, giving a Segment 1 current of $0.3159 \times 577.35\text{ A} = \mathbf{182\text{ A}}$ ($79\%$ of the assumed $230\text{ A}$ cable rating). All buses remain comfortably within $216.2\text{--}253.0\text{ V}$.

---

## A.5 Case B: Midday Rooftop PV Export

*Assumptions recap:* Modelling ~15 solar homes per bus each exporting ~4.7 kW net at unity power factor gives $-70\text{ kW} + j0\text{ kVAR}$ per bus ($S_{2,\text{pu}} = S_{3,\text{pu}} = -70 / 400 = -0.175 + j0\text{ pu}$). Because $P < 0$, current flows backward toward the transformer and voltage rises along the street.

* **Quick linearised estimate:** $V_1 \approx 1.0411\text{ pu}$ ($240.4\text{ V}$), $V_2 \approx 1.0815\text{ pu}$ ($249.8\text{ V}$), $V_3 \approx 1.1074\text{ pu}$ ($255.7\text{ V}$).
* **BFS Iteration 1:** $\lvert V_{1,\text{pu}}^{(1)} \rvert = 1.0412$, $\lvert V_{2,\text{pu}}^{(1)} \rvert = 1.0819$, $\lvert V_{3,\text{pu}}^{(1)} \rvert = 1.1090\text{ pu}$.
* **BFS Converged** (tolerance $< 10^{-4}\text{ pu}$ reached by **iteration 4**; verified to 8 iterations): **$V_1 = 1.0407\text{ pu}$ ($240.3\text{ V}$)**, **$V_2 = 1.0791\text{ pu}$ ($249.2\text{ V}$)**, and **$V_3 = 1.1045\text{ pu}$ ($255.1\text{ V}$)**.
* **Thermal & Voltage Verdict:** At the converged voltages, the per-unit load currents are $\lvert I_{2,\text{pu}} \rvert = 0.175 / 1.0791 = 0.1622\text{ pu}$ and $\lvert I_{3,\text{pu}} \rvert = 0.175 / 1.1045 = 0.1584\text{ pu}$ (with nearly identical phase angles), giving $\lvert I_{\text{seg1,pu}} \rvert = 0.3206\text{ pu}$ and:
  $$I_{\text{seg1}} = 0.3206 \times 577.35\text{ A} = \mathbf{185\text{ A}} \quad (80\%\text{ of assumed } 230\text{ A cable rating, thermally compliant})$$
  However, **Bus 3 reaches $255.1\text{ V}$, breaching the $253.0\text{ V}$ statutory upper limit**.

---

## A.6 Case C (Sensitivity): Midday PV + Volt-VAr Absorption

*Mechanism & assumptions recap:* Under AS/NZS 4777.2:2020 [8], **inverter Volt-VAr response** instructs rooftop solar inverters to absorb inductive reactive power ($+Q$) whenever local bus voltage rises and approaches the $253\text{ V}$ ceiling. Inverters act like a small inductive load on the line, creating a reactive voltage drop ($+X \cdot Q$) that partially counteracts the real-power voltage rise ($-R \cdot \lvert P \rvert$). Assuming ~15 inverters per bus each absorb $\approx 2\text{ kVAR}$ yields $+30\text{ kVAR}$ per bus ($+30 / 400 = +0.075\text{ pu}$), giving $S_{2,\text{pu}} = S_{3,\text{pu}} = \mathbf{-0.175 + j0.075\text{ pu}}$ *(assuming inverter VA headroom; in practice, real power would be slightly curtailed at full absorption)*.

> **Notes on how Volt-VAr works:** Absorbing reactive power ($+Q$) = inverter behaving as an **inductive load** while simultaneously exporting real power ($-P$), creating a $+X \cdot Q / \lvert V \rvert$ voltage drop that partially offsets the $-R \cdot \lvert P \rvert / \lvert V \rvert$ solar rise. Under *AS/NZS 4777.2:2020* [8] (Western Power's **Australia B** profile [7]), inverters run at unity PF inside a $220\text{--}235\text{ V}$ deadband and ramp reactive absorption <u>linearly</u> from the $235\text{ V}$ breakpoint up to $40\%$ of rated VA at the $255\text{ V}$ breakpoint; Case C models a simplified fixed-absorption snapshot near that upper ramp.

* **BFS Converged** (tolerance $< 10^{-4}\text{ pu}$ reached by **iteration 4**; verified to 8 iterations): $V_1 = 1.0346\text{ pu}$ ($238.9\text{ V}$), $V_2 = 1.0693\text{ pu}$ ($246.9\text{ V}$), and **$V_3 = 1.0924\text{ pu}$ ($252.3\text{ V}$)**.
* **Thermal & Voltage Trade-off:** Absorbing $60\text{ kVAR}$ total reduces Bus 3 voltage by only **$2.8\text{ V}$** (bringing it just inside $253.0\text{ V}$), while increasing Segment 1 current from $185\text{ A}$ to **$203\text{ A}$** ($\lvert I_{\text{seg1,pu}} \rvert = 0.3523\text{ pu} \times 577.35\text{ A}$, or $88\%$ of assumed $230\text{ A}$ cable rating).

---

## A.7 Summary Results & Key Findings

| Case | Method | $V_1$ (pu / V) | $V_2$ (pu / V) | $V_3$ (pu / V) | Seg. 1 Current | Compliance ($216.2\text{--}253\text{ V}$, $\le 230\text{ A}$) |
|---|---|---|---|---|---|---|
| **A: Evening Peak** | Quick $\Delta V$ | 1.0314 / 238.2 | 0.9946 / 229.7 | 0.9691 / 223.8 | — | — |
| **A: Evening Peak** | **BFS Converged** | **1.0310 / 238.1** | **0.9922 / 229.1** | **0.9660 / 223.1** | **182 A** | **Pass ✔** |
| **B: Midday PV** | Quick $\Delta V$ | 1.0411 / 240.4 | 1.0815 / 249.8 | 1.1074 / 255.7 | — | — |
| **B: Midday PV** | **BFS Converged** | **1.0407 / 240.3** | **1.0791 / 249.2** | **1.1045 / 255.1** | **185 A** | **Fail (Bus 3 > 253 V) ✘** |
| **C: PV + Volt-VAr** | **BFS Converged** | **1.0346 / 238.9** | **1.0693 / 246.9** | **1.0924 / 252.3** | **203 A** | **Pass (Marginal) ✔** |

### Key Engineering Takeaways

1. **Voltage-constrained hosting capacity:** In this illustrative benchmark, Bus 3 breaches $253.0\text{ V}$ under midday export while the cable remains at $80\%$ thermal loading, strongly indicating that steady-state <u>voltage rise</u>, rather than thermal ampacity, is likely to be the _first binding constraint_ on similar Perth LV feeders (to be quantified on the full 55-house network).
2. **Legacy tap headroom & $R/X$ trade-off:** The $415\text{ V}$ ($1.0375\text{ pu}$) secondary keeps evening voltages above the $216.2\text{ V}$ limit used here ($223.1\text{ V}$ at Bus 3, although this would fall below the $225.6\text{ V}$ lower limit of WA's $240\text{ V} \pm 6\%$ supply [1]), but leaves narrow headroom for solar export. Because the $95\text{ mm}^2$ aluminium cable is heavily resistive ($R/X \approx 4.6$), Volt-VAr absorption provides only modest voltage relief at the cost of higher line current and real power ($I^2R$) losses.
3. **Approximation vs. exact solver:** The linearised $\Delta V$ formula tracks the converged steady-state AC load flow within $\sim 0.3\%$ (neglecting line losses and voltage angles), making it a reliable sanity check, while the converged BFS values above serve as the $<1\%$ validation benchmark for `notebooks/01_three_bus_validation.ipynb`.

---

## References

[1] Western Power, *Technical Rules*, Revision 3, Clauses 2.2.2(a) and 3.6.2(c), Dec. 2016. [Online]. Available: https://www.westernpower.com.au/resources-education/manuals-guidelines-and-standards/technical-rules/

[2] *Power Transformers – Part 5: Ability to Withstand Short Circuit*, IEC 60076-5:2006, Table 1, 2006.

[3] Olex (Nexans), *Single Core Aluminium Conductor XLPE Insulated PVC Sheathed Cable (95 mm²) Datasheet*. [Online]. Available: https://media.mmem.com.au/Datasheets/Olex/Olex_XLPE_PVC_1C_Alum.pdf

[4] *Electrical Installations – Selection of Cables – Part 1.1: Cables for Alternating Voltages up to and Including 0.6/1 kV – Typical Australian Installation Conditions*, AS/NZS 3008.1.1:2025, 2025.

[5] Western Power, "Standard Connection Service Capacity." [Online]. Available: https://www.westernpower.com.au/resources-education/industry-resources/electrical-contractors/standard-connection-service-capacity/

[6] Energy Policy WA, "State of Energy WA – Solar." [Online]. Available: https://stateofenergy.wa.gov.au/learn/solar

[7] Western Power, *Basic Embedded Generator Connection Technical Requirements*, Table 4.1; Cl. 4.9.2.2, Jan. 2026. [Online]. Available: https://www.westernpower.com.au/resources-education/technical-documentation/distribution-network-documentation/basic-embedded-generator-connection-technical-requirements/

[8] *Grid Connection of Energy Systems via Inverters – Part 2: Inverter Requirements*, AS/NZS 4777.2:2020 (Amendments No. 1–3, 2021–2026), 2020.

[9] *Electromagnetic Compatibility (EMC) – Steady State Voltage Limits in Public Electricity Systems*, AS 61000.3.100—2011 (incorporating Amendment No. 1, 2016), 2011.

[10] Western Power, *Distribution Design Catalogue – Transformers*. [Online]. Available: https://www.westernpower.com.au/resources-education/technical-documentation/distribution-network-documentation/distribution-design-catalogue/

[11] Western Power, *Underground Distribution Schemes Manual*, 12th ed., Cl. 5.3.9.1, Apr. 2024. [Online]. Available: https://www.westernpower.com.au/resources-education/industry-resources/construction-and-development/