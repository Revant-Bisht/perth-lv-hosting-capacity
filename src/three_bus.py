"""3-bus LV benchmark feeder (Appendix A): pandapower model and hand-calc BFS reference.

Provides three core functions:
    - build_net: Construct the pandapower network for a given operating case.
    - solve_bfs: Perform hand-calculated backward/forward sweep (as in Appendix A.3).
    - compare: Compare Appendix A.7, exact hand BFS, and pandapower results.
"""

# Requires the packages in requirements.txt (activate .venv first)

import numpy as np
import pandas as pd
import pandapower as pp

# ---------------------------------------------------------------------------
# Feeder & statutory parameters (as written in report/appendix_hand_calc.md)
# ---------------------------------------------------------------------------
S_BASE_MVA = 0.4                                 # 400 kVA base
V_LV_BASE_KV = 0.4                               # 400 V line-to-line base
V_PH_BASE = V_LV_BASE_KV * 1000 / np.sqrt(3)     # ~ 230.94 V phase base
I_BASE_A = S_BASE_MVA * 1000 / (np.sqrt(3) * V_LV_BASE_KV)   # 577.35 A base

R_OHM_PER_KM, X_OHM_PER_KM = 0.32, 0.07          # Cable resistance and reactance (ohm/km)
SEG_KM = {"seg1": 0.15, "seg2": 0.20}            # Segment lengths (km)
I_MAX_KA = 0.230                                 # Assumed cable rating (kA)
V_MAX, V_MIN = 253.0, 216.2                      # AS 61000.3.100 upper/lower limits (V, phase)

# Per-bus complex power, LOAD convention (+P consumed, +Q absorbed), in kW / kVAr

# Store as dictionary keyed by case letter
CASES = {
    "A": {"label": "A: Evening peak",  "p_kw":  60.0, "q_kvar": 15.0},
    "B": {"label": "B: Midday PV",     "p_kw": -70.0, "q_kvar":  0.0},
    "C": {"label": "C: PV + Volt-VAr", "p_kw": -70.0, "q_kvar": 30.0},
}

# Appendix Table A.7 (rounded, as published) - |V| in volts, Seg 1 current in amps
# Use for comparison with hand-calculated BFS and pandapower results
APPENDIX_A7 = {
    "A": {"V1": 238.1, "V2": 229.1, "V3": 223.1, "I_seg1": 182},
    "B": {"V1": 240.3, "V2": 249.2, "V3": 255.1, "I_seg1": 185},
    "C": {"V1": 238.9, "V2": 246.9, "V3": 252.3, "I_seg1": 203},
}

# ---------------------------------------------------------------------------
# 1. Network construction and load/PV assignment
# ---------------------------------------------------------------------------

def build_net(case):
    """
    Build the 3-bus LV benchmark pandapower network for one operating case
        (A, B, or C)

    Args:
        case: "A", "B", or "C" (key in CASES).

    Returns:
        net: Configured pandapowerNet ready for pp.runpp().
    """
    # Extract the parameters for the selected case
    case_params = CASES[case]

    # Initialize empty pandapower network
    net = pp.create_empty_network(
        name=f"3-bus LV benchmark, case {case}",
        sn_mva=S_BASE_MVA
    )

    # Initialize buses (HV and LV) - 22 kV HV slack + 3 LV street buses on a 400 V base
    # vn_kv specifies nominal voltage base in kV
    bus_hv = pp.create_bus(net, vn_kv=22.0, name="HV 22 kV")
    bus_1 = pp.create_bus(net, vn_kv=V_LV_BASE_KV, name="Bus 1")
    bus_2 = pp.create_bus(net, vn_kv=V_LV_BASE_KV, name="Bus 2")
    bus_3 = pp.create_bus(net, vn_kv=V_LV_BASE_KV, name="Bus 3")

    # Create 22 kV external grid upstream (slack bus)
    pp.create_ext_grid(
        net, bus=bus_hv, vm_pu=1.0, va_degree=0.0, name="22 kV grid (slack)"
        )

    # Create distribution transformer T1 (from HV to LV bus)
    # Rating of 22/0.415 kV gives 1.0375 pu off-nominal tap on 0.4 kV base
    # Nameplate rating written out on purpose (not S_BASE_MVA): the transformer's
    # kVA is a physical property, independent of the per-unit base chosen above.

    pp.create_transformer_from_parameters(
        net,
        # Bus connections and rated power
        hv_bus=bus_hv,
        lv_bus=bus_1,
        sn_mva=0.4,

        # Rated voltages
        vn_hv_kv=22.0,
        vn_lv_kv=0.415,

        # Impedance parameters
        vk_percent=4.0,
        vkr_percent=1.0,

        # No-load parameters
        pfe_kw=0.0,
        i0_percent=0.0,

        # Phase displacement and identification
        shift_degree=0.0,   # real Dyn11 = 330 deg (LV leads HV by 30 deg); 0 matches hand calc
        name="T1",
    )

    # Create underground 95 mm^2 Al XLPE LV line cable segments (segment 1 and segment 2)
    pp.create_line_from_parameters(
        net,
        # Bus connections and length
        from_bus=bus_1,
        to_bus=bus_2,
        length_km=SEG_KM["seg1"],

        # Electrical parameters
        r_ohm_per_km=R_OHM_PER_KM,
        x_ohm_per_km=X_OHM_PER_KM,
        c_nf_per_km=0.0,

        # Thermal rating and identification
        max_i_ka=I_MAX_KA,
        name="seg1",
    )

    pp.create_line_from_parameters(
        net,
        # Bus connections and length
        from_bus=bus_2,
        to_bus=bus_3,
        length_km=SEG_KM["seg2"],

        # Electrical parameters
        r_ohm_per_km=R_OHM_PER_KM,
        x_ohm_per_km=X_OHM_PER_KM,
        c_nf_per_km=0.0,

        # Thermal rating and identification
        max_i_ka=I_MAX_KA,
        name="seg2",
    )

    # Create residential load (Case A) or rooftop PV export (Cases B & C)
    p_mw = case_params["p_kw"] / 1000       # conversion to MW and Mvar
    q_mvar = case_params["q_kvar"] / 1000

    for bus in (bus_2, bus_3):
        bus_name = net.bus.name[bus]        # get name for current bus for labeling
        if p_mw >= 0:       # consumption -> load (load convention: +P consumed, +Q absorbed)
            pp.create_load(net, bus=bus, p_mw=p_mw, q_mvar=q_mvar, name=f"load {bus_name}")
        else:          # PV export -> sgen (generation convention: flip both signs)
            pp.create_sgen(net, bus=bus, p_mw=-p_mw, q_mvar=-q_mvar + 0.0, name=f"PV {bus_name}")

    return net         # network object created (buses, lines, loads, transformers)


# ---------------------------------------------------------------------------
# 2. BFS solver (to verify hand calc)
# ---------------------------------------------------------------------------

def solve_bfs(case, tol=1e-4, max_iter=50):
    """
    Solve the 3-bus radial feeder using BFS as detailed in Appendix A.3.
    Solver results are verified against pandapower's internal Newton-Raphson (NR) solution.

    Args:
        case: "A", "B", or "C" (key in CASES).
        tol: Convergence threshold for max bus voltage magnitude change (pu).
        max_iter: Safety cap on iterations.

    Returns:
        v: Complex NumPy array [V1, V2, V3] in pu.
        i_seg1: Complex Segment 1 current in pu.
        iteration: Number of iterations taken to converge.
    """
    # Convert case data to per-unit
    c = CASES[case]
    s_pu = complex(c["p_kw"], c["q_kvar"]) / (S_BASE_MVA * 1000)

    # Per-unit impedances (400 kVA, 400 V base)
    z_base = V_LV_BASE_KV**2 / S_BASE_MVA
    z_t = complex(0.010, np.sqrt(4**2 - 1**2) / 100) * (0.415 / 0.400) ** 2
    z1 = SEG_KM["seg1"] * complex(R_OHM_PER_KM, X_OHM_PER_KM) / z_base
    z2 = SEG_KM["seg2"] * complex(R_OHM_PER_KM, X_OHM_PER_KM) / z_base

    # Initialize all bus voltages to no-load source voltage (1.0375 p.u.)
    v_src = 0.415 / 0.400
    v = np.full(3, v_src, dtype=complex)    # v[0] = V1, v[1] = V2, v[2] = V3

    for iteration in range(1, max_iter + 1):
        # Backward sweep: compute load currents and sum toward source
        i2 = np.conj(s_pu / v[1])
        i3 = np.conj(s_pu / v[2])
        i_seg1 = i2 + i3

        # Forward sweep: update bus voltages outward from source
        v1 = v_src - z_t * i_seg1
        v2 = v1 - z1 * i_seg1
        v3 = v2 - z2 * i3
        v_new = np.array([v1, v2, v3])

        # Convergence check on voltage magnitude change
        max_change = np.max(np.abs(np.abs(v_new) - np.abs(v)))
        v = v_new
        if max_change < tol:
            break

    # Recompute final segment 1 current based on converged voltages
    i_seg1 = np.conj(s_pu / v[1]) + np.conj(s_pu / v[2])
    return v, i_seg1, iteration


# ---------------------------------------------------------------------------
# 3. Comparison function for one case
# ---------------------------------------------------------------------------
def compare(case):
    """
    Compare Appendix A.7, exact hand BFS, and pandapower NR for one case.

    Args:
        case: "A", "B", or "C" (key in CASES).

    Returns:
        df: pandas DataFrame with voltages (V), angles (deg), Segment 1 current (A),
            and the corresponding differences / percentage errors.
    """

    # 1. Run pandapower (Newton-Raphson) and exact hand BFS
    net = build_net(case)           # Build network for the given case
    pp.runpp(net, algorithm="nr", calculate_voltage_angles=True, tolerance_mva=1e-9)
    v_bfs, i_bfs, _ = solve_bfs(case, tol=1e-10)

    # Extract LV buses only (index 0 is the 22 kV HV bus)
    lv_buses = net.res_bus.loc[1:3]
    appendix_ref = APPENDIX_A7[case]
    rows = []                       # initialize list to store comparison rows

    # 2. Bus voltage magnitudes (V, phase-to-neutral)
    for k in range(3):          # Loop over the three LV buses
        bus_num = k + 1
        v_app = appendix_ref[f"V{bus_num}"]             # Appendix A.7 reference voltage for this bus
        v_hand = abs(v_bfs[k]) * V_PH_BASE              # Hand-calculated BFS voltage for this bus
        v_pp = lv_buses["vm_pu"].iloc[k] * V_PH_BASE    # Pandapower-calculated voltage for the bus
        diff = v_pp - v_hand                            # difference between the two.
        rows.append({                                   # append the following bus voltage comparison row
            "case": case,
            "quantity": f"V{bus_num} (V)",
            "appendix": v_app,
            "hand_exact": v_hand,
            "pandapower": v_pp,
            "abs_diff": diff,
            "err_vs_hand_%": 100 * diff / abs(v_hand),
            "err_vs_appendix_%": 100 * (v_pp - v_app) / v_app,
            })

    # 3. Bus voltage angles (in degrees) — judged on abs_diff only (percentage error blows up near 0 deg)
    for k in range(3):
        bus_num = k + 1
        ang_hand = np.degrees(np.angle(v_bfs[k]))
        ang_pp = lv_buses["va_degree"].iloc[k]

        rows.append({
            "case": case,
            "quantity": f"angle{bus_num} (deg)",
            "appendix": np.nan,
            "hand_exact": ang_hand,
            "pandapower": ang_pp,
            "abs_diff": ang_pp - ang_hand,
            "err_vs_hand_%": np.nan,
            "err_vs_appendix_%": np.nan,
            })

    # 4. Segment 1 current (in Amperes)
    i_app = appendix_ref["I_seg1"]                      # Appendix A.7 segment 1 reference current
    i_hand = abs(i_bfs) * I_BASE_A                      # Hand-calculated BFS current for segment 1
    i_pp = net.res_line["i_from_ka"].iloc[0] * 1000     # Pandapower-calculated current for segment 1
    diff = i_pp - i_hand

    rows.append({
        "case": case,
        "quantity": "I_seg1 (A)",
        "appendix": i_app,
        "hand_exact": i_hand,
        "pandapower": i_pp,
        "abs_diff": diff,
        "err_vs_hand_%": 100 * diff / abs(i_hand),
        "err_vs_appendix_%": 100 * (i_pp - i_app) / i_app,
    })

    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# Self-test: run with python src/three_bus.py
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    # Quick self-test: run all cases and verify < 1% error vs Appendix A.7
    results = pd.concat([compare(c) for c in CASES], ignore_index=True)

    max_app_err = results["err_vs_appendix_%"].abs().max()   # Maximum absolute error vs A.7
    max_hand_err = results["err_vs_hand_%"].abs().max()      # Maximum absolute error vs exact BFS
    max_ang_diff = results.loc[
        results["quantity"].str.startswith("angle"), "abs_diff"
    ].abs().max()                                            # Maximum absolute angle difference vs BFS

    print(results.to_string(index=False))                    # Print the full comparison table
    print(f"\nMax |error| vs Appendix A.7 : {max_app_err:.3f} %  (limit < 1.0 %)")
    print(f"Max |error| vs exact BFS    : {max_hand_err:.2e} %")
    print(f"Max |angle diff| vs BFS     : {max_ang_diff:.2e} deg")

    # Check that all errors are within acceptable limits
    assert max_app_err < 1.0, "Failed < 1% Appendix A.7 check"
    assert max_hand_err < 1e-4, "Failed exact BFS vs pandapower check"
    assert max_ang_diff < 1e-4, "Failed angle check"
    print("\nALL CHECKS PASSED.")
