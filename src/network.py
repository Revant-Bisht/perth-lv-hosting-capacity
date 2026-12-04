"""Perth-style LV feeder model adapted from the IEEE European LV Test Feeder (pandapower)

Provides three core functions for balanced steady-state power-flow studies:
    - build_network: Load and re-parameterise the 906-bus IEEE LV feeder
        as a balanced Perth-style network.
    - set_operating_point: Applies/sets the per-house load and rooftop PV generation
        for one snapshot.
    - summarise: Extract key voltage, current, and loading metrics after runpp.
"""

# Requires the packages in requirements.txt (activate .venv first)

import numpy as np
import pandas as pd
import pandapower as pp
import pandapower.networks as pn

# ---------------------------------------------------------------------------
# Perth network & statutory parameters (same as those in report/appendix_hand_calc.md)
# ---------------------------------------------------------------------------
V_HV_KV = 22.0                                 # Western Power HV distribution (kV, line-to-line)
V_LV_BASE_KV = 0.4                             # LV per-unit base (230/400 V)
V_PH_BASE = V_LV_BASE_KV * 1000 / np.sqrt(3)   # Phase-to-neutral base (~230.94 V)

TRAFO_SN_MVA = 0.4                             # 400 kVA street transformer (T1)
TRAFO_VN_LV_KV = 0.415                         # Legacy 415 V tap (1.0375 pu no-load)
TRAFO_VK_PERCENT = 4.0                         # Short-circuit impedance (%)
TRAFO_VKR_PERCENT = 1.0                        # Resistive impedance component (%)

V_MAX = 253.0                                  # AS 61000.3.100 upper limit (V, phase)
V_MIN = 216.2                                  # AS 61000.3.100 lower limit (V, phase)


# ---------------------------------------------------------------------------
# 1. Network construction
# ---------------------------------------------------------------------------
def build_network(scenario="on_peak_566"):
    """
    Load the IEEE European LV feeder and adapt it to a balanced Perth model.

    Re-parameterises the raw 906-bus IEEE benchmark as follows:
        - HV bus: 11 kV -> 22 kV; LV buses: 0.416 kV -> 0.4 kV base; slack -> 1.0 pu.
        - Transformer: 0.8 MVA 11/0.416 kV -> 400 kVA 22/0.415 kV, Dyn11 (T1).
        - Houses: 55 single-phase asymmetric loads -> 55 balanced 3-phase loads
            plus 55 rooftop PV static generators (initialised to 0 MW).
        - Cables: Kept as in the original IEEE feeder (r, x per km, lengths, topology etc.).

    Args:
        scenario: IEEE load scenario name (used only to load the base topology).

    Returns:
        net: Configured pandapowerNet (network) ready for set_operating_point() and pp.runpp().
    """
    net = pn.ieee_european_lv_asymmetric(scenario)

    # 1. Set voltage bases and upstream slack bus (every LV bus to 0.4 kV, HV slack bus to 22 kV)
    hv_bus = net.trafo.at[0, "hv_bus"]
    net.bus["vn_kv"] = V_LV_BASE_KV
    net.bus.at[hv_bus, "vn_kv"] = V_HV_KV
    net.ext_grid["vm_pu"] = 1.0
    net.ext_grid["va_degree"] = 0.0

    # 2. Re-parameterise distribution transformer to Perth T1 (22/0.415 kV, 400 kVA, Dyn11)
    trafo_params = {
        # Rating and nominal voltages
        "std_type": None,
        "sn_mva": TRAFO_SN_MVA,
        "vn_hv_kv": V_HV_KV,
        "vn_lv_kv": TRAFO_VN_LV_KV,

        # Impedance and no-load losses
        "vk_percent": TRAFO_VK_PERCENT,
        "vkr_percent": TRAFO_VKR_PERCENT,
        "pfe_kw": 0.0,
        "i0_percent": 0.0,

        # Phase shift, tap, and vector group (Dyn11 -> LV leads by 30 deg = 330 deg lag!)
        "shift_degree": 330.0,
        "tap_pos": 0.0,                     # Off-nominal tap position (0 = nominal)
        "vector_group": "Dyn",              # Used only by runpp_3ph (stretch goal)
    }
    for col, val in trafo_params.items():   # Apply each parameter to transformer row 0
        net.trafo.at[0, col] = val          # Done cell-by-cell to avoid mixed-dtype warnings

    # 3. Replace single-phase asymmetric loads with balanced load + PV sgen per house

    # Save each house's bus ID and name before clearing the original table
    houses = net.asymmetric_load[["bus", "name"]].copy()

    # Drop original single-phase loads so pp.runpp() does not double-count them
    net.asymmetric_load.drop(net.asymmetric_load.index, inplace=True)

    # Attach one balanced 3-phase load and one PV sgen (0 MW) to each house bus
    for bus, name in houses.itertuples(index=False):    # .itertuples returns namedtuples for each row
        pp.create_load(net, bus=bus, p_mw=0.0, q_mvar=0.0, name=name)
        pp.create_sgen(net, bus=bus, p_mw=0.0, q_mvar=0.0, name=f"PV_{name}", type="PV")

    return net


# ---------------------------------------------------------------------------
# 2. Operating point assignment
# ---------------------------------------------------------------------------
def set_operating_point(net, load_kw, pv_kw, load_pf=0.97):
    """
    Apply residential load and rooftop PV output across all houses.

    Accepts either a single scalar (uniform snapshot across all 55 houses) or
    a 55-element list/array/Series in house order (for time-series and Monte-Carlo runs).

    Args:
        net: network created by build_network() (pandapowerNet object).
        load_kw: Active load per house in kW (load convention, +P consumed).
        pv_kw: Active PV output per house in kW (generation convention, +P generated, unity PF).
        load_pf: Lagging load power factor (default 0.97, matching Appendix A).

    Returns:
        net: The updated network (modified in place) (pandapowerNet object).
    """
    # Convert to plain arrays so values are applied by position, not by pandas index
    # (a Series with a different index would otherwise silently give NaN loads)
    load_kw = np.asarray(load_kw, dtype=float)
    pv_kw = np.asarray(pv_kw, dtype=float)

    # Lagging load absorbs reactive power: Q = P * tan(arccos(PF))
    q_kvar = load_kw * np.tan(np.arccos(load_pf))

    # Convert kW/kVAr to MW/Mvar for pandapower
    net.load["p_mw"] = load_kw / 1000.0
    net.load["q_mvar"] = q_kvar / 1000.0
    net.sgen["p_mw"] = pv_kw / 1000.0
    net.sgen["q_mvar"] = 0.0

    return net


# ---------------------------------------------------------------------------
# 3. Result summary helper
# ---------------------------------------------------------------------------
def summarise(net):
    """
    Extract key voltage, thermal, and power-flow metrics after pp.runpp().

    Args:
        net: Solved pandapowerNet (after running pp.runpp).

    Returns:
        pandas.Series: Key constraint metrics for the LV network.
            One-row-per-metric pandas Series.
    """

    # Exclude the 22 kV HV slack bus so voltage limits reflect LV buses only
    hv_bus = net.trafo.at[0, "hv_bus"]
    lv_buses = net.res_bus.drop(index=hv_bus)

    v_min_v = lv_buses["vm_pu"].min() * V_PH_BASE   # Minimum voltage in V
    v_max_v = lv_buses["vm_pu"].max() * V_PH_BASE   # Maximum voltage in V

    # Total active power losses across all LV cables and the street transformer (sum of pl_mw) in kW
    losses_kw = (net.res_line["pl_mw"].sum() + net.res_trafo["pl_mw"].sum()) * 1000.0

    return pd.Series({
        "V_min (V)": v_min_v,
        "V_max (V)": v_max_v,
        "V_min bus": lv_buses["vm_pu"].idxmin(),    # Bus with minimum voltage
        "V_max bus": lv_buses["vm_pu"].idxmax(),    # Bus with maximum voltage
        "Max line current (A)": net.res_line["i_ka"].max() * 1000.0,  # Avoid dummy 421 A loading_%
        "Trafo loading (%)": net.res_trafo["loading_percent"].iloc[0],
        "Grid import (kW)": net.res_ext_grid["p_mw"].sum() * 1000.0,
        "Losses (kW)": losses_kw,
        "V_max OK": v_max_v <= V_MAX,   # returns True if maximum voltage is within limit
        "V_min OK": v_min_v >= V_MIN,   # returns True if minimum voltage is within limit
    })


# ---------------------------------------------------------------------------
# Self-test: run with python src/network.py
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    net = build_network()

    snapshots = [               # List of operating point scenarios: (label, load_kw, pv_kw)
        ("Evening peak (2 kW/house, no PV)", 2.0, 0.0),
        ("Midday 100% PV (0.3 kW load, 5 kW PV)", 0.3, 5.0),
    ]

    for label, load_kw, pv_kw in snapshots:
        # For set operating point (load_kw, pv_kw), run power flow and summarise results
        set_operating_point(net, load_kw, pv_kw)
        pp.runpp(net)
        print(f"\n--- {label} ---")
        print(summarise(net).to_string())

