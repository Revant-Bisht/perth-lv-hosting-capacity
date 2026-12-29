# Perth LV Feeder Rooftop-Solar Hosting Capacity & Community Battery Study

Power-flow, Monte-Carlo hosting-capacity, and short-circuit study of a 55-customer residential low-voltage (LV) feeder under Perth solar conditions, built in Python with `pandapower`.

**Author:** Revant Bisht - BEng (Hons) Electrical & Electronic Engineering, University of Western Australia

**Portfolio Links:** [revant-bisht.github.io](https://revant-bisht.github.io/) · [Technical Blog](https://revantblogs.vercel.app/)

**Status:** Work in progress (target `v1.0`: early 2027, subject to change)

---

## 1. Overview

High residential rooftop PV penetration on Western Australia's South West Interconnected System (SWIS) causes reverse power flow during midday minimum-load periods, pushing LV street voltages past statutory limits and overloading distribution assets.

Collectively, rooftop solar is now the largest generator in the SWIS: it is installed in about 40% of households, and SWIS demand fell to a record minimum of 383 MW on 16 Nov 2025, driven by mild weather and high rooftop solar output (AEMO, *WEM Fact Sheet*). AEMO forecasts distributed rooftop PV capacity to almost double, from ~3,100 MW in 2026-27 to ~6,000 MW by 2035-36, with distributed batteries growing from ~550 MW to ~2,300 MW over the same period (AEMO, *2026 WEM ESOO*).

This repository models a Perth-parameterised LV residential feeder to quantify:
1. **Baseline hosting capacity** before steady-state voltage or thermal limits are breached.
2. **Hosting-capacity gains** from four mitigations: fixed power factor, **AS/NZS 4777.2:2020** Volt-VAr / Volt-Watt inverter response, off-load transformer tap adjustment, and a community-scale battery.
3. **Fault-level adequacy** under **IEC 60909** short-circuit analysis at the distribution transformer LV busbar and remote feeder extremities.

---

## 2. Hosting-Capacity Definition
**Hosting capacity** is defined in this study as the maximum rooftop PV penetration (% of customers with a rooftop PV system of **6.6 kWp DC on a 5 kW inverter**, output clipped at 5 kW AC, unity power factor; reported alongside aggregate inverter capacity per customer, i.e. kW AC averaged over all 55 customers) at which **fewer than 5% of stochastic Monte-Carlo allocations** violate any of the following steady-state constraints under a worst-case midday snapshot:

* **Upper voltage limit:** $V \le 253.0\text{ V}$ phase-to-neutral ($1.10\text{ p.u.}$ on the standard's $230\text{ V}$ base)
* **Lower voltage limit:** $V \ge 216.2\text{ V}$ ($0.94\text{ p.u.}$ on the same base)
  * The simulation uses a $400\text{ V}$ line-to-line base ($230.9\text{ V}$ per phase), on which these limits are $1.0955$ and $0.9362\text{ p.u.}$, so all checks are made in volts.
* **Thermal limits:** Cable and distribution transformer loading $\le 100\%$ of rated ampacity / kVA

---

## 3. Scope

### In Scope (`v1.0`)
* **Hand-calculation benchmark:** 3-bus per-unit load flow solved by hand and cross-checked against `pandapower` ($<1\%$ voltage and power-flow error).
* **LV Feeder network model:** IEEE European LV Test Feeder (906 buses, 55 residential loads) re-parameterised to a $22\text{ kV}/400\text{ V}$ ($50\text{ Hz}$) Australian distribution feeder.
* **Representative-day time-series load flow:** Two contrasting operating days (a clear-sky spring weekend with low midday load for overvoltage, and a summer weekday evening peak) combining Perth PVGIS PV data with Ausgrid residential load profiles.
  * Run at **30 / 60 / 90% PV penetration** (plus a 100% check against the static snapshot), with one fixed, nested random selection of PV houses. The three evenly spaced levels span moderate to near-saturated uptake. They bracket *where* overvoltage begins and show *how* voltage rises with penetration; the exact threshold is left to the finer Monte-Carlo sweep.
* **Snapshot Monte-Carlo hosting capacity:** Stochastic PV placement from $0\%$ to $100\%$ penetration at a worst-case midday snapshot (minimum daytime load, peak solar output), recording the first binding constraint.
* **Mitigation comparison:** Fixed power factor, AS/NZS 4777.2:2020 Volt-VAr and Volt-Watt curves, transformer tap adjustment, and a community-scale battery sized and sited for midday export absorption.
* **Short-circuit / protection check:** IEC 60909 three-phase fault currents ($I_k''$) at the LV busbar and feeder end compared against typical LV HRC fuse curves (single-phase-to-earth faults included only if valid zero-sequence line parameters are available).
* **Technical report:** 12–20 page study report (`report/`) documenting assumptions, methodology, results, and limitations.

### Out of Scope / Stretch Goals
* Full three-phase unbalanced load flow and voltage unbalance factor (VUF) assessment (static snapshot check completed in `02_ieee_feeder_perth.ipynb`).
* Full-year / seasonal Monte-Carlo time-series simulation.
* Linear-programming optimal battery dispatch.
* DIgSILENT PowerFactory replication of the 3-bus benchmark.

---

## 4. Assumptions & Limitations

* **Voltage limits used:** This study uses **AS 61000.3.100** ($230/400\text{ V} +10\%/-6\%$, i.e. **$216.2\text{–}253.0\text{ V}$**). WA itself still runs on $240/415\text{ V} \pm 6\%$ ($225.6\text{–}254.4\text{ V}$; Western Power *Technical Rules*, Revision 3, Clauses 2.2.2(a) and 3.6.2(c)), although reviews by EPWA and the ERA propose moving to $230/400\text{ V}$ (**AS IEC 60038**, $\pm 10\%$, i.e. $207\text{–}253\text{ V}$: the same ceiling as used here, but a lower floor). The national limit was chosen because rooftop solar pushes voltage up, and its $253.0\text{ V}$ ceiling is slightly stricter than WA's $254.4\text{ V}$. For low voltage the opposite is true, as WA's $225.6\text{ V}$ floor is stricter: the lowest voltage modelled so far ($226.8\text{ V}$, summer evening) clears it by only $1.2\text{ V}$.
* **How the limits are checked:** AS 61000.3.100 allows brief excursions: its limits apply to 99% of the 10-minute average voltages measured over a week. This study is stricter and flags any half-hour outside the limits, because it models single worst-case days rather than full weeks.
* **Load vs. solar data sources:** The Ausgrid Solar Home dataset supplies **Sydney residential load shapes only** (placed on Perth local time as a proxy for Perth household demand); **PVGIS** supplies **Perth** solar irradiance and PV output profiles. See [`data/README.md`](data/README.md) for sources, licences, and processing details.
* **Balanced baseline:** Baseline load flow and Monte-Carlo runs assume balanced three-phase loading. Single-phase customer clustering can produce higher local voltage rise than a balanced model predicts: the `runpp_3ph` check in `02_ieee_feeder_perth.ipynb` puts the worst phase ~4.9 V above the balanced result at 100% PV, so balanced results are optimistic.
* **Cable temperature:** The IEEE cable resistances are used as published, and match conductors at about 20 °C. Cables carrying heavy current run hotter, which raises their resistance, so real voltage rise would be slightly higher than modelled (about 1.4 V higher at 90% PV in a one-off check at 45 °C).
* **Inverter response:** Baseline inverters export at unity power factor and do not react to voltage, so that the benefit of each mitigation can be measured against a clear starting point. In practice Western Power requires new inverters to use the AS/NZS 4777.2 **Australia B** settings (absorbing reactive power above 235 V and cutting output above 250 V); these are studied as a mitigation case.
* **PV system size & export:** Each PV house has a 6.6 kWp DC array on a 5 kW AC inverter (output clipped at 5 kW, unity power factor in the baseline). This is the standard WA residential system: the SAA Technical Requirements (clause 4.1) require the inverter's AC rating to be at least 75% of the array's peak power (so at most 6.67 kWp on 5 kW), and WA's Distributed Energy Buyback Scheme treats a 6.6 kWp / 5 kVA system as 5 kW. A 5 kW inverter keeps each house within Western Power's 5 kW maximum net export limit; the study assumes every PV house may export up to that limit (i.e. not held to the 1.5 kW static limit). The 6.6 kWp / 5 kW system represents the installed fleet: new small-scale systems now average 10.5 kW (Clean Energy Regulator, Q2 2026, nationwide). PV output is taken from PVGIS per 1 kWp (AC, after 14% system losses), multiplied by 6.6 and capped at 5 kW, so changing the array size does not require new PVGIS data. An unoversized 5 kWp array is reported as a sensitivity case only: it lowers the peak voltage at 90% PV from 255.4 V to 251.6 V.
* **Representative worst day:** Sat 27 Oct 2012 is the clear-sky spring weekend day with the lowest midday load. It has the 3rd-highest peak net export of the 363 days in the dataset, within 0.03 kW per house of the highest, so it represents a worst case but is not the single most extreme day.
* **Snapshot Monte-Carlo:** Hosting-capacity curves evaluate a worst-case coincident minimum-load / peak-irradiance snapshot rather than full-year time series; time-of-day battery state-of-charge effects are evaluated separately in the representative-day simulations.

---

## 5. Validation Criteria

* [x] 3-bus `pandapower` load flow matches hand per-unit calculations within $<1\%$ across bus voltage magnitudes, angles, and branch flows.
* [ ] 100% power-flow convergence across all representative-day timesteps and Monte-Carlo trials. *(Representative days complete: all 336 half-hourly load flows in `04_timeseries_worst_day.ipynb` converged; Monte-Carlo trials pending.)*
* [ ] All four mitigation cases compared on an identical feeder topology, seed set, and constraint definition.
* [ ] IEC 60909 prospective fault currents verified against standard LV fuse time-current characteristics.

---

## 6. Key Results

*Results will be populated upon completion of `v1.0`.*

**Interim finding (worst-day time series, `04_timeseries_worst_day.ipynb`, one fixed PV layout, balanced model):** feeder-end voltage peaks at 11:30 and first exceeds 253 V between 60% PV (249.8 V) and 90% PV (255.4 V, 33 of 55 houses above the limit for 4 hours). Transformer loading peaks at only 54.3% at 90% PV, so voltage becomes a binding constraint well before the transformer reaches its rating (cable currents are checked against real ampacities in the next notebook).

| Scenario | Hosting Capacity (% Customers) | Hosting Capacity (kW AC / Customer) | First Binding Constraint | Max Feeder Voltage (V) |
|---|---|---|---|---|
| Baseline (Unity PF) | TBD | TBD | TBD | TBD |
| Fixed PF (0.95 inductive) | TBD | TBD | TBD | TBD |
| AS/NZS 4777.2 Volt-VAr + Volt-Watt | TBD | TBD | TBD | TBD |
| Transformer Off-Load Tap (−2.5% / −5%) | TBD | TBD | TBD | TBD |
| Community-Scale Battery (TBD kWh) | TBD | TBD | TBD | TBD |

---

## 7. Repository Structure

```text
perth-lv-hosting-capacity/
├── README.md               # Project scope, assumptions, setup, and results
├── LOG.md                  # Working log of progress and decisions
├── requirements.txt        # Pinned Python 3.11 dependencies
├── LICENSE                 # MIT License
├── data/
│   ├── README.md           # Data sources, licences, checksums, and processing notes
│   ├── raw/                # Cached PVGIS JSON (committed); Ausgrid CSV (local only)
│   ├── processed/          # Cleaned 30-minute load and PV profiles
│   └── results/            # Time-series study outputs (CSV)
├── notebooks/              # Validation, data-pipeline, and exploratory notebooks
├── src/                    # Simulation modules (three_bus, network, profiles, timeseries)
│   └── __init__.py
├── figures/                # Exported plots for the report
│   └── diagrams/           # Hand-drawn and schematic diagrams (e.g. SLDs)
└── report/                 # Technical study report and appendices
```

## 8. Environment Setup and How to Reproduce

Requires **Python 3.11** (for full compatibility with `pandapower` and `numba` on Apple Silicon macOS).

```bash
# 1. Clone the repository
git clone https://github.com/Revant-Bisht/perth-lv-hosting-capacity.git
cd perth-lv-hosting-capacity

# 2. Create and activate a Python 3.11 virtual environment
python3.11 -m venv .venv
source .venv/bin/activate

# 3. Install pinned dependencies
python -m pip install --upgrade pip setuptools wheel
python -m pip install -r requirements.txt

# 4. Verify pandapower installation
python -c "import pandapower as pp; print('pandapower version:', pp.__version__)"
```

### How to Run
```bash
# 1. 3-bus hand-calculation validation
jupyter notebook notebooks/01_three_bus_validation.ipynb

# 2. 55-house Perth-adapted IEEE LV feeder static snapshots
jupyter notebook notebooks/02_ieee_feeder_perth.ipynb

# 3. Build aligned 30-minute PV + load profiles (download raw Ausgrid CSV first; see data/README.md)
jupyter notebook notebooks/03_data_profiles.ipynb

# 4. Worst-day time series at 30 / 60 / 90% PV (optional module self-test first)
python -m src.timeseries
jupyter notebook notebooks/04_timeseries_worst_day.ipynb

# 5. Monte-Carlo and short-circuit studies (planned)
# python -m src.run_hosting_capacity
# python -m src.run_short_circuit
```

---

## 9. References
1. **AS 61000.3.100—2011** (incorporating Amendment No. 1, March 2016) — *Electromagnetic compatibility (EMC), Part 3.100: Limits — Steady state voltage limits in public electricity systems*, Table 2 ($V_{1\%} \ge 216\text{ V}$, $V_{99\%} \le 253\text{ V}$ phase-to-neutral, 10-minute r.m.s. values over one week).
2. **AS/NZS 4777.2:2020** — *Grid connection of energy systems via inverters, Part 2: Inverter requirements* (Amendments No. 1, Oct 2021; No. 2, Aug 2024; No. 3, Dec 2026). Volt-Watt and Volt-VAr set-points: Tables 3.6 and 3.7.
3. **Western Power** — *Technical Rules*, Revision 3 (1 December 2016), Clause 2.2.2(a) (*Steady State Power Frequency Voltage*: below 6 kV, $\pm 6\%$ normal, $\pm 8\%$ maintenance, $\pm 10\%$ emergency) and Clause 3.6.2(c) (connection voltages: 6.6/11/22/33 kV HV; 240 V or 415 V LV). Available: https://www.westernpower.com.au/resources-education/manuals-guidelines-and-standards/technical-rules/; see also EPWA *PSSR Standards Review — Stage 3 Consultation Paper (Proposal 20)*, Sep 2025.
4. **IEC 60909-0** — *Short-circuit currents in three-phase AC systems*.
5. **IEEE PES Distribution System Analysis Subcommittee** — *European Low Voltage Test Feeder* (bundled via `pandapower.networks`).
6. **PVGIS 5.3** (Joint Research Centre, European Commission) — *Photovoltaic Geographical Information System* (`seriescalc` API, PVGIS-ERA5 reanalysis database) for Perth, WA. Available: https://joint-research-centre.ec.europa.eu/photovoltaic-geographical-information-system-pvgis/getting-started-pvgis/api-non-interactive-service_en (PVGIS © European Union, 2001–2026; free to use without restriction). See also Hersbach et al. (2020), "The ERA5 global reanalysis", *Q. J. R. Meteorol. Soc.*, 146, 1999–2049.
7. **Ausgrid** — *Solar Home Electricity Data* (300 residential customers, 30-minute demand profiles, 2012–13). Originally released under CC BY 3.0 AU (2014); official Ausgrid and NSW Government pages have since been withdrawn (404 / access denied as of Dec 2026). Archived copy available via P. Haessig (verified by reproducing the 2012–13 mean annual consumption of 6,387 kWh published in Ausgrid's Aug 2014 notes; SHA-256 recorded in `data/README.md`): https://pierreh.eu/ausgrid-solar-data/. Raw Ausgrid CSVs are not redistributed in this repository; see `data/README.md` for download and verification instructions. Companion peer-reviewed paper: E. L. Ratnam, S. R. Weller, C. M. Kellett, and A. T. Murray (2017), "Residential load and rooftop PV generation: an Australian distribution network dataset", *Int. J. Sustainable Energy*, 36(8), 787–806. DOI: https://doi.org/10.1080/14786451.2015.1100196.
8. **Western Power** — *Basic Embedded Generator (EG) Connection Technical Requirements*, Rev 5 (23 January 2026; mandatory from 1 May 2026), Table 4.1 (Large LV networks: 30 kVA maximum aggregate inverter capacity, 15 kVA single-phase generation limit, 1.5 kW static / 5 kW maximum net export limit) and §4.3.1. Available: https://www.westernpower.com.au/resources-education/technical-documentation/distribution-network-documentation/basic-embedded-generator-connection-technical-requirements/
9. **Energy Policy WA** — *Energy Buyback Schemes* (last updated 12 December 2024): Distributed Energy Buyback Scheme (DEBS) eligibility 500 W–5 kW; "A 6.6kW solar PV system with 5kVa inverter is accepted as having a generating capacity of 5kW." Available: https://www.wa.gov.au/organisation/energy-policy-wa/distributed-energy-buyback-scheme-debs
10. **Solar Accreditation Australia** — *SAA Technical Requirements*, Version 2.1 (17 December 2026), clause 4.1 *PV to Inverter Ratio – No Batteries* (inverter nominal AC power output not less than 75% of array peak power) and clause 4.2 worked example (6,600 Wp array on a 5,000 W inverter). Available via https://saaustralia.com.au/scheme-administration/. SRES accreditation requirement: Clean Energy Regulator — *Small-scale renewable energy systems*. Available: https://cer.gov.au/schemes/renewable-energy-target/small-scale-renewable-energy-scheme/small-scale-renewable-energy-systems
11. **AEMO** — *The Wholesale Electricity Market* (fact sheet): rooftop solar collectively the largest SWIS generator, installed in about 40% of households, 19.5% of SWIS generation in 2024-25; SWIS minimum demand record 383 MW (16 November 2025). Available: https://www.aemo.com.au/-/media/files/learn/fact-sheets/2025/wem-fact-sheet.pdf
12. **AEMO** — *2026 Wholesale Electricity Market Electricity Statement of Opportunities (WEM ESOO)*, Version 2 (15 July 2026), p. 7 (distributed rooftop PV ~3,100 MW in 2026-27 to ~6,000 MW by 2035-36; distributed batteries ~550 MW to ~2,300 MW) and §2.6 (minimum demand outlook). Available: https://www.aemo.com.au/-/media/files/electricity/wem/planning_and_forecasting/esoo/2026/2026-wem-electricity-statement-of-opportunities.pdf
13. **Clean Energy Regulator** — *Quarterly Carbon Market Report – June Quarter 2026*, Consumer energy resources: average small-scale solar system size 10.5 kW in Q2 2026, above 10 kW for the past 4 quarters. Available: https://cer.gov.au/markets/reports-and-data/quarterly-carbon-market-reports/quarterly-carbon-market-report-june-quarter-2026/consumer-energy-resources
14. **L. Thurner et al.** (2018), "pandapower — An Open-Source Python Tool for Convenient Modeling, Analysis, and Optimization of Electric Power Systems", *IEEE Trans. Power Syst.*, 33(6), 6510–6521. DOI: https://doi.org/10.1109/TPWRS.2018.2829021
