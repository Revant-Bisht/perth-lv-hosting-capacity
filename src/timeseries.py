"""
Time-series (quasi-static) load flow simulation for the Perth LV feeder.

Solves one balanced load flow per 30-minute step over a full day, feeding the
aligned profiles from `data/processed/` into the network from `src/network.py`.
Each step is an independent steady-state solution: nothing carries over between steps
(no battery state of charge, no tap changer or inverter control dynamics implemented yet).

Based on the available resources (see README.md section 9 References), a standard/typical
WA residential rooftop PV system is assumed:

    6.6 kWp DC panels/array on a 5.0 kW AC inverter (unity PF).

    - SAA Technical Requirements (v2.1, Dec 2026) Cl. 4.1: requires the inverter
      nominal AC rating to be at least 75% of array peak power (<= 6.67 kWp on
      a 5 kW inverter for SRES STC eligibility).
    - Energy Policy WA's Distributed Energy Buyback Scheme (DEBS) accepts a
      6.6 kWp array on a 5 kVA inverter as a 5 kW residential system.
    - Clipping in pv_output_kw() models the 5.0 kW inverter AC rating rather than
      a net site export limit; because household demand is non-negative, net
      export automatically stays within Western Power's 5 kW metro export limit.


This file provides four functions:
    - load_day:      Slice one calendar day (48 half-hours) from the processed load and PV profiles.
    - pv_houses:     Choose which houses have rooftop PV at a given penetration level (fixed seed).
    - pv_output_kw:  Turn the per-kWp PV profile into each house's PV output (with inverter clipping).
    - run_day:       Solve the 48 load flows and collect voltages, currents and loading per step.
"""


# Requires the packages in requirements.txt (activate .venv first)

# Standard libraries
import time                    # For performance measurement (self-test only)
from pathlib import Path

# Third-party libraries
import numpy as np
import pandas as pd
import pandapower as pp

# Local project modules
from src.network import V_PH_BASE, build_network, set_operating_point, summarise


# ---------------------------------------------------------------------------
# Study constants
# ---------------------------------------------------------------------------
N_HOUSES = 55                 # Houses on the IEEE European LV feeder (net.load rows 0-54)
STEPS_PER_DAY = 48            # 30-min intervals per day, labelled by interval start (00:00-23:30 AWST)

# Standard WA residential PV system (see module docstring and README.md section 4 for SAA / DEBS basis)
PV_KWP = 6.6                  # DC array size per PV house (kWp)
INVERTER_KW = 5.0             # AC inverter rating per PV house (in kW, unity PF; clipping cap)

SEED = 2026                   # Project seed (matches customer sampling in 03_data_profiles.ipynb)


# ---------------------------------------------------------------------------
# 1. Input preparation
# ---------------------------------------------------------------------------
def load_day(proc_dir, date):
    """
    Read the processed 30-minute profiles and return one calendar day of each.

    Args:
        proc_dir: Path to data/processed/ (holds the CSVs written by the profiles notebook).
        date: Calendar date in Perth time, e.g. "2012-10-27".

    Returns:
        tuple:
            - loads (pandas.DataFrame): 48 x 55 household demand in kW (house_00 ... house_54).
            - pv_per_kwp (pandas.Series): 48 PV values in kW per kWp installed.
    """
    proc_dir = Path(proc_dir)

    # Normalise so load_day can accept and handle strings, datetime.date, or pd.Timestamp
    date_str = pd.Timestamp(date).strftime("%Y-%m-%d")

    # Timestamps were saved with their +08:00 offset; parse them back as timezone-aware AWST
    all_loads = pd.read_csv(proc_dir / "load_55_houses_30min.csv", index_col=0, parse_dates=True)
    all_pv = pd.read_csv(proc_dir / "pv_per_kwp_30min.csv", index_col=0, parse_dates=True).iloc[:, 0]

    # Partial-string indexing on a date selects every half-hour of that day
    loads = all_loads.loc[date_str].copy()              # copy() detaches from the full year
    pv_per_kwp = all_pv.loc[date_str].copy()

    # Guard against missing/short days (e.g. the two dropped daylight-saving dates) or misaligned timestamps
    assert loads.shape == (STEPS_PER_DAY, N_HOUSES), (
        f"{date_str}: expected ({STEPS_PER_DAY}, {N_HOUSES}) load table, got {loads.shape}"
    )
    assert loads.index.equals(pv_per_kwp.index), (
        f"{date_str}: load and PV timestamps are not aligned"
    )
    return loads, pv_per_kwp


def pv_houses(penetration_pct, n_houses=N_HOUSES, seed=SEED):
    """
    Return a True/False flag per house marking which houses have rooftop PV.

    Houses are drawn in one fixed random order so penetration levels are nested:
    every house with PV at 30% also has PV at 60% and 90%. Differences between
    cases therefore come strictly from added PV, not a different random layout.

    Args:
        penetration_pct: Share of houses with PV, in whole percent (type: int, 0-100).
        n_houses: Number of houses on the feeder (default 55).
        seed: Random seed for the fixed house order (default 2026).

    Returns:
        numpy.ndarray: Boolean array of length n_houses (True = house has PV).
    """
    # Reject floats, booleans, and out-of-range values that can cause silent slicing bugs
    is_int = isinstance(penetration_pct, (int, np.integer)) and not isinstance(penetration_pct, bool)

    # Validate that penetration_pct is an integer in the range 0-100
    assert is_int and 0 <= penetration_pct <= 100, (
        f"penetration_pct must be an integer 0-100 (e.g. 30 for 30%), got {penetration_pct!r}"
    )

    # Integer arithmetic rounds half up (30% of 55 = 16.5 -> 17), avoiding Python's banker's rounding
    n_pv = (penetration_pct * n_houses + 50) // 100

    # Shuffle house indices once with the fixed seed, then assign PV to the first n_pv houses
    rng = np.random.default_rng(seed)
    order = rng.permutation(n_houses)               # random permutation of house indices
    has_pv = np.zeros(n_houses, dtype=bool)         # initialize all houses as not having PV
    has_pv[order[:n_pv]] = True                     # first n_pv houses in that order get PV (set to True)
    return has_pv                                   # Return 1D bool array indicating which houses have PV


def pv_output_kw(pv_per_kwp, has_pv, kwp=PV_KWP, inverter_kw=INVERTER_KW):
    """
    Build the per-house PV output table (kW) for one day.

    Args:
        pv_per_kwp: Normalized PV profile in kW per kWp (pandas.Series, one value per step).
        has_pv: Boolean flag per house, from pv_houses(). Indicates which houses have PV installed.
        kwp: DC array size of each PV house (kWp, default PV_KWP = 6.6).
        inverter_kw: AC inverter output cap per PV house in kW, unity PF (default INVERTER_KW = 5.0).

    Returns:
        pandas.DataFrame: PV AC output in kW, indexed by timestamp (as in pv_per_kwp), one column per house
            (house_00, ..., house_54). Houses without PV are 0.0 kW at every step.
    """
    # Scale the normalized 1 kWp roof curve to the DC array size, then cap AC output at the inverter rating
    # (NumPy arrays for fast element-wise computation)
    per_house = np.minimum(pv_per_kwp.to_numpy() * kwp, inverter_kw)

    # Convert True/False mask to 1.0/0.0 (np.asarray accepts both NumPy arrays and lists)
    mask = np.asarray(has_pv, dtype=float)

    # Build a (steps x 1) * (1 x houses) grid in one step; each column is the PV curve or all zeros
    # PV houses get the curve (x 1.0), non-PV houses get 0.0 kW at every half-hour (x 0.0)
    table = np.outer(per_house, mask)                                   # outer product of two arrays
    columns = [f"house_{i:02d}" for i in range(len(mask))]              # "house_00" .. "house_54"
    return pd.DataFrame(table, index=pv_per_kwp.index, columns=columns)


# ---------------------------------------------------------------------------
# 2. Time-series solve
# ---------------------------------------------------------------------------
def run_day(net, loads_kw, pv_kw):
    """
    Run (solve) one balanced AC load flow per 30-minute time step and collect the network results.

    Raises pandapower's LoadflowNotConverged error if any step fails to converge; i.e., a
    complete run confirms 100% convergence across all timestamps.

    Assumes `net` has 1-to-1 aligned rows in `net.load` and `net.sgen` (as built
    by `src.network.build_network()`, where row `i` of both tables belongs to
    `house_{i:02d}` and non-PV houses remain in `net.sgen` at 0.0 kW). Values
    are written by column position inside `set_operating_point()`.

    Args:
        net: Feeder network from src.network.build_network() (updated in place at each step).
        loads_kw: Household demand in kW (rows = timestamps, columns = houses in net.load order).
        pv_kw: PV AC output in kW, same timestamps and house columns as loads_kw, in net.sgen order.

    Returns:
        dict[str, pandas.DataFrame]: Three tables, each indexed by timestamp:
            - "summary": Key feeder metrics per step from src.network.summarise()
                 (V_min/V_max, currents, loading, import, losses).
            - "v_house": Phase-to-neutral voltage (V) at each of the 55 house buses. One column per house.
            - "i_line": Current (A) in all 905 cable segments (raw amps; IEEE cable ratings are placeholders).
    """
    # Confirm load and PV tables line up identically and match the number of houses in `net`
    assert loads_kw.index.equals(pv_kw.index), "Load and PV must share the same timestamps"
    assert loads_kw.columns.equals(pv_kw.columns), "Load and PV must share the same house columns"
    assert loads_kw.shape[1] == len(net.load), (
        f"Expected {len(net.load)} house columns to match net.load, got {loads_kw.shape[1]}"
    )

    # Look up the bus IDs for the 55 houses once (out of 906 LV buses total)
    house_buses = net.load["bus"].to_numpy()

    # Iterate over each timestamp and collect one row per half-hour in plain lists,
    # then convert to DataFrames ONLY once at the end
    # (Growing df row by row is slow = O(n^2); use lists and convert once = O(n))
    summary_rows, v_house_rows, i_line_rows = [], [], []

    for i, t in enumerate(loads_kw.index):
        # Push the current half-hour's load (P + lagging Q) and PV (P) into the network
        set_operating_point(net, loads_kw.loc[t], pv_kw.loc[t])

        # Step 0 starts fresh ("auto"); later steps warm-start from the previous half-hour's
        # voltages ("results") so Newton-Raphson converges in fewer iterations
        # LoadflowNotConverged error will be raised if it fails
        pp.runpp(net, init="auto" if i == 0 else "results")

        # Record feeder-wide metrics, house voltages (pu -> V), and all cable currents (kA -> A)
        summary_rows.append(summarise(net))
        v_house_rows.append(net.res_bus.loc[house_buses, "vm_pu"].to_numpy() * V_PH_BASE)
        i_line_rows.append(net.res_line["i_ka"].to_numpy() * 1000.0)

    # Pack the three results lists into a dict of three DataFrames
    return {
        "summary": pd.DataFrame(summary_rows, index=loads_kw.index),
        "v_house": pd.DataFrame(v_house_rows, index=loads_kw.index, columns=loads_kw.columns),
        "i_line": pd.DataFrame(i_line_rows, index=loads_kw.index, columns=net.line.index),
    }


# ---------------------------------------------------------------------------
# Self-test: run with python -m src.timeseries (from the repo root)
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    # Locate data/processed/ relative to this file so the test works from any working directory
    project_root = Path(__file__).parent.parent         # root directory
    proc_dir = project_root / "data" / "processed"      # processed data directory
    test_date = "2012-10-27"                            # Worst PV export day

    # 1. Verify PV house counts and nesting (30% subset of 60% subset of 90%)
    m0 = pv_houses(0)               # Set of houses with 0%, 30%, ..., 100% PV penetration
    m30 = pv_houses(30)
    m60 = pv_houses(60)
    m90 = pv_houses(90)
    m100 = pv_houses(100)

    assert (m0.sum(), m30.sum(), m60.sum(), m90.sum(), m100.sum()) == (0, 17, 33, 50, 55)
    assert m60[m30].all() and m90[m60].all(), "PV penetration masks are not nested"

    # 2. Load the worst export day and verify inverter clipping and non-PV zeros (e.g., 30% penetration)
    loads_kw, pv_per_kwp = load_day(proc_dir, test_date)
    pv_30 = pv_output_kw(pv_per_kwp, m30)

    # 1e-12 tolerance for floating-point comparisons
    assert pv_30.to_numpy().max() <= INVERTER_KW + 1e-12, "PV output exceeded inverter cap"
    # Every single non-PV house should have zero output
    assert (pv_30.loc[:, ~m30].to_numpy() == 0.0).all(), "Non-PV houses have non-zero output"

    # 3. Build the feeder once and time all five penetration scenarios
    net = build_network()
    penetrations = (0, 30, 60, 90, 100)

    # Header for self-test results
    print(f"Self-test on {test_date} ({PV_KWP} kWp / {INVERTER_KW} kW inverter, seed={SEED})")
    print(
        f"{'PV %':>5} | {'Houses':>6} | {'V_min (V)':>9} | "
        f"{'V_max (V)':>9} | {'Trafo (%)':>9} | {'Time (s)':>8}"
    )
    print("-" * 60)

    t_total_start = time.perf_counter()         # Record start time for the entire self-test
    v_max_by_pct = {}                           # Initialize dict to store max voltage by penetration %

    for pct in penetrations:
        has_pv = pv_houses(pct)
        pv_kw = pv_output_kw(pv_per_kwp, has_pv)

        t_start = time.perf_counter()           # Record start time for current penetration scenario
        res = run_day(net, loads_kw, pv_kw)     # Run simulation
        elapsed = time.perf_counter() - t_start # Elapsed time

        # Check that all three output tables have the expected dimensions
        assert len(res["summary"]) == STEPS_PER_DAY
        assert res["v_house"].shape == (STEPS_PER_DAY, N_HOUSES)
        assert res["i_line"].shape == (STEPS_PER_DAY, len(net.line))

        # Key summary statistics for current penetration scenario
        v_min = res["summary"]["V_min (V)"].min()
        v_max = res["summary"]["V_max (V)"].max()
        trafo_max = res["summary"]["Trafo loading (%)"].max()
        v_max_by_pct[pct] = v_max

        # Formatting
        print(
            f"{pct:>4d}% | {int(has_pv.sum()):>6d} | "
            f"{v_min:>9.2f} | {v_max:>9.2f} | {trafo_max:>9.1f} | {elapsed:>8.2f}"
        )

    # With nested PV on a sunny export day, each higher penetration adds midday reverse power flow
    # Peak voltage must rise as penetration 0% -> 100%. If not, break the test.
    assert (
        v_max_by_pct[0]
        < v_max_by_pct[30]
        < v_max_by_pct[60]
        < v_max_by_pct[90]
        < v_max_by_pct[100]
    ), "Expected peak voltage to increase monotonically across nested PV scenarios"

    total_elapsed = time.perf_counter() - t_total_start
    print("-" * 60)
    print(f"All self-test checks passed in {total_elapsed:.2f} s.")