# Perth LV Feeder Rooftop-Solar Hosting Capacity & Community Battery Study

Power-flow, Monte-Carlo hosting-capacity, and short-circuit study of a 55-customer residential low-voltage (LV) feeder under Perth solar conditions, built in Python with `pandapower`.

**Author:** Revant Bisht - BEng (Hons) Electrical & Electronic Engineering, University of Western Australia

**Portfolio Links:** [revant-bisht.github.io](https://revant-bisht.github.io/) · [Technical Blog](https://revantblogs.vercel.app/)

**Status:** Work in progress (target `v1.0`: Dec 2026)

---

## 1. Overview

High residential rooftop PV penetration on Western Australia's South West Interconnected System (SWIS) causes reverse power flow during midday minimum-load periods, pushing LV street voltages past statutory limits and overloading distribution assets.

This repository models a Perth-parameterised LV residential feeder to quantify:
1. **Baseline hosting capacity** before steady-state voltage or thermal limits are breached.
2. **Hosting-capacity gains** from four mitigations: fixed power factor, **AS/NZS 4777.2:2020** Volt-VAr / Volt-Watt inverter response, off-load transformer tap adjustment, and a community-scale battery.
3. **Fault-level adequacy** under **IEC 60909** short-circuit analysis at the distribution transformer LV busbar and remote feeder extremities.

---

## 2. Hosting-Capacity definition
**Hosting capacity** is defined in this study as the maximum rooftop PV penetration (% of customers with a 5 kW system, reported alongside aggregate kW per customer) at which **fewer than 5% of stochastic Monte-Carlo allocations** violate any of the following steady-state constraints under a worst-case midday snapshot:

* **Upper voltage limit:** $V \le 1.10\text{ p.u.}$ ($253.0\text{ V}$ phase-to-neutral on a $230\text{ V}$ base)
* **Lower voltage limit:** $V \ge 0.94\text{ p.u.}$ ($216.2\text{ V}$)
* **Thermal limits:** Cable and distribution transformer loading $\le 100\%$ of rated ampacity / kVA

---

## 3. Scope

### In Scope (`v1.0`)
* **Hand-calculation benchmark:** 3-bus per-unit load flow solved by hand and cross-checked against `pandapower` ($<1\%$ voltage and power-flow error).
* **LV Feeder network model:** IEEE European LV Test Feeder (906 buses, 55 residential loads) re-parameterised to a $22\text{ kV}/400\text{ V}$ ($50\text{ Hz}$) Australian distribution feeder.
* **Representative-day time-series load flow:** Two contrasting operating days (a clear-sky spring weekend with low midday load for overvoltage, and a summer weekday evening peak) combining Perth PVGIS PV data with Ausgrid residential load profiles.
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

* **Nominal voltage & statutory limits:** Under Western Power's *Technical Rules* (Revision 3, 1 Dec 2016, Clauses 2.2.2(a) and 3.6.2(c)) and the *Electricity Act 1945 (WA)* s. 25(1)(d), WA's standard metropolitan LV supply is $240/415\text{ V} \pm 6\%$ ($225.6\text{–}254.4\text{ V}$) during normal operation ($\pm 8\%$ during maintenance conditions), with ongoing EPWA/ERA Technical Rules reviews proposing alignment to $230/400\text{ V}$ (**AS IEC 60038**). This study adopts the Australian steady-state standard **AS 61000.3.100** ($230/400\text{ V} +10\%/-6\%$, i.e., **$216.2\text{–}253.0\text{ V}$**) as the primary limit because $253.0\text{ V}$ is slightly more conservative than WA's $254.4\text{ V}$ ceiling and aligns directly with **AS/NZS 4777.2:2020** inverter voltage-response setpoints.
* **Load vs. solar data sources:** The Ausgrid Solar Home dataset supplies **Sydney residential load shapes only** (placed on Perth local time as a proxy for Perth household demand); **PVGIS** supplies **Perth** solar irradiance and PV output profiles. See [`data/README.md`](data/README.md) for sources, licences, and processing details.
* **Balanced baseline:** Baseline load flow and Monte-Carlo runs assume balanced three-phase loading. Single-phase customer clustering can produce higher local voltage rise than a balanced model predicts.
* **Snapshot Monte-Carlo:** Hosting-capacity curves evaluate a worst-case coincident minimum-load / peak-irradiance snapshot rather than full-year time series; time-of-day battery state-of-charge effects are evaluated separately in the representative-day simulations.

---

## 5. Validation Criteria

* [x] 3-bus `pandapower` load flow matches hand per-unit calculations within $<1\%$ across bus voltage magnitudes, angles, and branch flows.
* [ ] 100% power-flow convergence across all representative-day timesteps and Monte-Carlo trials.
* [ ] All four mitigation cases compared on an identical feeder topology, seed set, and constraint definition.
* [ ] IEC 60909 prospective fault currents verified against standard LV fuse time-current characteristics.

---

## 6. Key Results

*Results will be populated upon completion of `v1.0`.*

| Scenario | Hosting Capacity (% Customers) | Hosting Capacity (kW / Customer) | First Binding Constraint | Max Feeder Voltage (V) |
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
│   └── processed/          # Cleaned 30-minute load and PV profiles
├── notebooks/              # Validation, data-pipeline, and exploratory notebooks
├── src/                    # Simulation modules (three_bus, network, profiles, etc.)
│   └── __init__.py
├── figures/                # Exported plots for the report
│   └── diagrams/           # Hand-drawn and schematic diagrams (e.g. SLDs)
└── report/                 # Technical study report and appendices
```

## 8. Environment setup and How to reproduce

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

# 4. Representative-day time-series, Monte-Carlo, and short-circuit studies (planned)
# python -m src.run_timeseries
# python -m src.run_hosting_capacity
# python -m src.run_short_circuit
```

---

## 9. References
1. **AS 61000.3.100** — *Electromagnetic compatibility (EMC): Steady state voltage limits in public electricity systems* ($230/400\text{ V} +10\%/-6\%$).
2. **AS/NZS 4777.2:2020** — *Grid connection of energy systems via inverters, Part 2: Inverter requirements*.
3. **Western Power** — *Technical Rules*, Revision 3 (1 December 2016), Clause 2.2.2(a) (*Steady State Power Frequency Voltage*: below 6 kV, $\pm 6\%$ normal, $\pm 8\%$ maintenance, $\pm 10\%$ emergency) and Clause 3.6.2(c) (connection voltages: 6.6/11/22/33 kV HV; 240 V or 415 V LV). Available: https://www.westernpower.com.au/resources-education/manuals-guidelines-and-standards/technical-rules/; see also *Electricity Act 1945 (WA)* s. 25(1)(d) and EPWA *PSSR Standards Review — Stage 3 Consultation Paper (Proposal 20)*, Sep 2025.
4. **IEC 60909-0** — *Short-circuit currents in three-phase AC systems*.
5. **IEEE PES Distribution System Analysis Subcommittee** — *European Low Voltage Test Feeder* (bundled via `pandapower.networks`).
6. **PVGIS 5.3** (Joint Research Centre, European Commission) — *Photovoltaic Geographical Information System* (`seriescalc` API, PVGIS-ERA5 reanalysis database) for Perth, WA. Available: https://joint-research-centre.ec.europa.eu/photovoltaic-geographical-information-system-pvgis/getting-started-pvgis/api-non-interactive-service_en (PVGIS © European Union, 2001–2026; free to use without restriction). See also Hersbach et al. (2020), "The ERA5 global reanalysis", *Q. J. R. Meteorol. Soc.*, 146, 1999–2049.
7. **Ausgrid** — *Solar Home Electricity Data* (300 residential customers, 30-minute demand profiles, 2012–13). Originally released under CC BY 3.0 AU (2014); official Ausgrid and NSW Government pages have since been withdrawn (404 / access denied as of Dec 2026). Archived copy available via P. Haessig (verified by reproducing the 2012–13 mean annual consumption of 6,387 kWh published in Ausgrid's Aug 2014 notes; SHA-256 recorded in `data/README.md`): https://pierreh.eu/ausgrid-solar-data/. Raw Ausgrid CSVs are not redistributed in this repository; see `data/README.md` for download and verification instructions. Companion peer-reviewed paper: E. L. Ratnam, S. R. Weller, C. M. Kellett, and A. T. Murray (2017), "Residential load and rooftop PV generation: an Australian distribution network dataset", *Int. J. Sustainable Energy*, 36(8), 787–806. DOI: https://doi.org/10.1080/14786451.2015.1100196.
