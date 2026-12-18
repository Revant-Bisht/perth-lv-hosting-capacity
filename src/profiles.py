"""
Time-series input profiles for the Perth LV hosting-capacity study.

Turns two public datasets into aligned 30-minute profiles on the Perth clock (AWST),
ready to be fed to network.set_operating_point() one half-hour at a time:
    - Rooftop PV:     PVGIS 5.3 (EU JRC) modelled output for Perth, per kWp installed.
    - Household load: Ausgrid Solar Home smart-meter data (300 Sydney homes, 2012-13),
                      used as a proxy because no public Perth household data exists.

This file provides six functions:
    - fetch_pvgis:          Download one PVGIS run for a Perth rooftop and save it as raw JSON.
    - pv_per_kwp_30min:     Turn that JSON into a 30-min PV profile (kW per kWp, AWST).
    - sha256:               Fingerprint a file, to confirm the local Ausgrid copy is the expected one.
    - load_ausgrid:         Reshape the Ausgrid CSV into one row per customer, half-hour and meter channel.
    - household_load:       Combine the load channels into one demand profile per customer.
    - clean_customers:      List the customers whose meter data passes basic quality rules.

Sources, licences and processing choices are documented in data/README.md.
"""

# Requires the packages in requirements.txt (activate .venv first)

# Standard libraries (included with Python)
import hashlib            # Cryptographic hashing: computes a SHA-256 checksum to verify the raw Ausgrid CSV is intact
import json               # JSON parser/writer: converts PVGIS API text into a Python dict and saves/loads it on disk
from pathlib import Path  # Object-oriented file paths: joins and reads/writes paths cleanly across macOS / Windows

# Third-party packages (installed via requirements.txt)
import pandas as pd       # Essential for data manipulation (reshaping, cleaning etc.) and aligning 30-min time series
import requests           # HTTP client: sends GET requests (URL + parameters) to fetch data from the PVGIS web API


# ---------------------------------------------------------------------------
# Location, API, and data constants
# ---------------------------------------------------------------------------
TZ = "Australia/Perth"                          # AWST = UTC+8 all year (WA has no daylight saving)
PVGIS_URL = "https://re.jrc.ec.europa.eu/api/v5_3/seriescalc"   # PVGIS 5.3 hourly time-series API endpoint (EU JRC)

# Note: PVGIS averages weather over a grid cell (~24 km by 28 km for ERA5),
# so Perth CBD coordinate used but the weather is representative of the surrounding area.
PERTH_LAT, PERTH_LON = -31.95, 115.86           # Perth CBD

# Expected SHA-256 checksum for the raw 'Solar home 2012-2013.csv' file (see data/README.md).
# Ausgrid withdrew the official download and raw CSVs are not committed to Git;
# This checksum is so that the user can verify that their locally downloaded mirror copy is intact + unaltered.
# Obtained via running command: shasum -a 256 "data/raw/ausgrid/Solar home 2012-2013.csv"
AUSGRID_2012_13_SHA256 = "e4be46b3c9991c65735a9545319a2f1c33be8e639c75a17a88e0323a8e5098be"

# NSW daylight-saving changeover dates in the 2012-13 Sydney (Ausgrid) load dataset.
# Clocks skip 02:00-03:00 on 2012-10-07 (readings = 0) and repeat it on 2013-04-07
# (readings are doubled). Both days are excluded so they don't corrupt the time series.
DST_DAYS = ["2012-10-07", "2013-04-07"]


# ---------------------------------------------------------------------------
# 1. Rooftop PV (PVGIS)
# ---------------------------------------------------------------------------
def fetch_pvgis(out_path, year_start=2012, year_end=2013, tilt=20, aspect=180, loss=14):
    """
    Query the PVGIS 5.3 API for a 1 kWp Perth rooftop array and cache the raw JSON to disk.

    Intended as a one-time download: once saved to `data/raw/` and committed to Git,
    subsequent runs should read the local JSON via `pv_per_kwp_30min()` rather than
    re-querying the API.
    Output normalised to 1 kWp so any array size can be modelled later by multiplication.

    Args:
        out_path: Destination path for the raw JSON (e.g. data/raw/pvgis_perth_2012-2013_20deg_N.json).
        year_start, year_end: Calendar years to request (PVGIS-ERA5 covers 2005-2023).
        tilt: Panel tilt from horizontal in degrees (typical Perth roof pitch: ~20).
        aspect: Panel azimuth in PVGIS convention (0 = south, 180 = north).
        loss: Combined system losses in % (PVGIS default 14: inverter, cabling, soiling).

    Returns:
        dict: Full PVGIS JSON response (echoed input metadata + hourly PV outputs).
    """

    # Query parameters, named as in the PVGIS 5.3 API documentation:
    # https://joint-research-centre.ec.europa.eu/photovoltaic-geographical-information-system-pvgis/getting-started-pvgis/api-non-interactive-service_en

    params = dict(
        lat=PERTH_LAT, lon=PERTH_LON,
        startyear=year_start, endyear=year_end,
        pvcalculation=1,               # Return modelled AC PV power (W), not just solar irradiance
        peakpower=1,                   # Normalize to 1 kWp (reference array for scaling to any array size)
        loss=loss,                     # Lumped non-thermal losses (inverter, cabling, soiling); PVGIS default = 14%
        angle=tilt,                    # Fixed roof pitch (setting PVGIS optimalangles=1 -> buggy for Perth and returns 0 deg)
        aspect=aspect,                 # PVGIS default 0 would face the panels south (wrong for Perth)
        mountingplace="building",      # Roof-mounted panels (run hotter than open-rack 'free' ones (~4 % less yield))
        raddatabase="PVGIS-ERA5",      # The only PVGIS weather database that covers Australia
        outputformat="json",           # Clean nested dict; avoids stripping header/footer text from CSV
    )

    # Send HTTP GET request (stitch `params` onto PVGIS_URL)
    r = requests.get(PVGIS_URL, params=params, timeout=120)
    r.raise_for_status()        # Raise a HTTPError if the request failed e.g., year out of range
    data = r.json()

    # PVGIS echoes back the inputs it actually used (wraps 180 to -179 for north).
    # Assert north-facing orientation so a wrong aspect cannot silently corrupt results.
    az = data["inputs"]["mounting_system"]["fixed"]["azimuth"]["value"]
    assert abs(abs(az) - 180) <= 1, f"Array is not facing north (azimuth={az})"

    # Cache raw JSON locally so future runs are offline and reproducible
    Path(out_path).write_text(json.dumps(data))
    return data


def pv_per_kwp_30min(raw_json_path):
    """
    Convert cached PVGIS hourly JSON into a 30-minute PV profile (normalized kW per kWp) in Perth time.

    PVGIS returns hourly average power in UTC, stamped at the midpoint of each hour
    (e.g. '0430' = mean over 04:00-05:00 UTC).
    To align with the 30-minute load data, manipulate the timestamps as follows:
        - Shift them to interval-start labels,
        - Convert to AWST (+08:00),
        - Expand to half-hourly steps via forward-fill (preserves exact daily energy w/o
            inventing sub-hourly cloud/weather changes).

    Args:
        raw_json_path: Path to the raw JSON file saved by `fetch_pvgis()`.

    Returns:
        pandas.Series: Normalised AC PV output (kW per kWp), indexed by 30-minute
            interval-start timestamps in `Australia/Perth` time.
            Multiply by an array size (kWp) to get a house's PV generation.
    """

    # Load cached JSON, extract list of hourly output records into a df
    raw = json.loads(Path(raw_json_path).read_text())
    hourly = pd.DataFrame(raw["outputs"]["hourly"])

    # Shift mid-hour UTC stamps (HH:30) back by 30 min to interval-start (HH:00)
    t = pd.to_datetime(hourly["time"], format="%Y%m%d:%H%M", utc=True) - pd.Timedelta(minutes=30)

    # Convert from UTC to AWST (UTC+8, no daylight saving) and create time series of PV output (kW/kWp)
    kw = pd.Series(
        hourly["P"].to_numpy() / 1000.0,   # PVGIS 'P' is in Watts (for 1 kWp) -> kW per kWp
        index=t.dt.tz_convert(TZ),         # timezone-aware index in AWST
        name="pv_kw_per_kwp",
    )

    # Build a 30-min index (cover the full range of the original hourly data)
    # end argument is extended by 30 min to include the final half-hour slot
    idx_30 = pd.date_range(kw.index[0], kw.index[-1] + pd.Timedelta(minutes=30), freq="30min")

    # Reindex original hourly series to the 30-min index. ffill each hourly value across both half-hours
    return kw.reindex(idx_30, method="ffill")


# ---------------------------------------------------------------------------
# 2. Household load (Ausgrid)
# ---------------------------------------------------------------------------
def sha256(path):
    """
    Compute the SHA-256 checksum (64-character hex string) of a local file.

    Used to verify that the locally downloaded Ausgrid CSV matches the exact,
    uncorrupted file tested in this study (`AUSGRID_2012_13_SHA256`), since the
    raw file is not committed to Git.

    Args:
        path: Path to the file to hash (str or pathlib.Path).

    Returns:
        str: Lowercase 64-character hexadecimal SHA-256 digest (matches `shasum -a 256`).
    """

    # "rb" = read file in binary mode (bytes) for cross-OS consistency
    with open(path, "rb") as f:
        # Python 3.11+ built-in: streams the file in fixed-size chunks in C (O(1) RAM),
        # feeds each chunk through SHA-256, and returns the 64-char hex string
        return hashlib.file_digest(f, "sha256").hexdigest()


def load_ausgrid(csv_path):
    """
    Read the raw Ausgrid CSV and reshape it into one row per 30-minute reading.
    The raw CSV stores 48 half-hour columns of metered energy (kWh)
    for each customer, day, and meter channel.

    Each column labelled by the end of each interval
    (e.g. '0:30' = 00:00-00:30, '0:00' = 23:30-24:00 of the same date).

    Function unpivots the 48 columns into rows, labels each timestamp by the
    start of its half-hour in local NSW time (no timezone attached yet), and
    converts half-hourly energy (kWh) into average power (kW = 2 * kWh).


    Args:
        csv_path: Path to an Ausgrid file, e.g. 'Solar home 2012-2013.csv'.

    Returns:
        pandas.DataFrame: Long-format table with columns:
            - customer:  Ausgrid customer ID (type: int)
            - timestamp: half-hour interval start (following NSW wall clock)
            - category:  Meter channel ('GC' = general consumption, 'CL' = controlled
                load / off-peak hot water, 'GG' = gross solar generation)
            - kw: Average power over the 30-minute interval (in kW)
    """
    # Skip CSV's row 0 (contains title); column headers start on Row 1
    wide = pd.read_csv(csv_path, skiprows=1)

    # Parse AUS DD/MM/YYYY dates explicitly so pandas never misreads them as US MM/DD/YYYY
    wide["date"] = pd.to_datetime(wide["date"], format="%d/%m/%Y")

    # Select the 48 half-hour columns ('0:30' .. '0:00') by the order they appear in the CSV
    time_cols = []
    for c in wide.columns:
        if ":" in c:
            time_cols.append(c)

    # Unpivot (wide -> long): collapse the 48 time columns into two columns ('end' and 'kwh')
    tidy = wide.melt(
        id_vars=["Customer", "Consumption Category", "date"],
        value_vars=time_cols,
        var_name="end",
        value_name="kwh",
    )

    # Build a lookup table from each column label to its start-time offset in minutes:
    # '0:30' -> 0 min (00:00), '1:00' -> 30 min (00:30), ..., '0:00' -> 1410 min (23:30)
    offset_mins = {}
    for i, col in enumerate(time_cols):
        offset_mins[col] = i * 30

    # Look up each row's minute offset, add it to the date to get the interval start
    minutes = tidy["end"].map(offset_mins)
    tidy["timestamp"] = tidy["date"] + pd.to_timedelta(minutes, unit="min")

    # Convert 30-minute energy (kWh) into average power (kW)
    tidy["kw"] = tidy["kwh"] * 2.0

    # Standardise column names to lowercase and drop intermediate helper columns
    return (
        tidy.rename(columns={"Customer": "customer", "Consumption Category": "category"})
            [["customer", "timestamp", "category", "kw"]]
    )


def household_load(tidy):
    """
    Combine each customer's consumption channels into one household demand table/profile.

    Total demand = GC + CL (general consumption + off-peak controlled load), matching
        Ausgrid's definition of household consumption.
    The GG solar channel is ignored; homes are gross-metered
        (so GC already captures full household demand)
    Rooftop PV is modelled separately using Perth PVGIS data.

    Args:
        tidy: Output DataFrame from load_ausgrid(csv_path).

    Returns:
        pandas.DataFrame: Average demand in kW, one row per half-hour timestamp,
            one column per Ausgrid customer ID.
            A customer without a CL channel gets their GC value.
            NaN appears only where a customer has no readings at all (missing days);
                clean_customers() excludes them.
    """
    # Keep only load channels (GC and CL); drop gross solar generation (GG)
    consumption = tidy[tidy["category"].isin(["GC", "CL"])]

    # Reshape into a table (rows = timestamps, columns = customer IDs) and sum GC + CL
    return consumption.pivot_table(
        index="timestamp",
        columns="customer",
        values="kw",
        aggfunc="sum",
    )


def clean_customers(tidy):
    """
    Return the customer IDs whose smart-meter data passes basic quality checks.

    Filtering rules - a customer must have (meet all of the following):
        - A full year of GC readings: 365 days x 48 half-hours = 17,520 values.
        - No day with zero consumption (i.e., dead meter or an empty house).
        - At most 1 kWh/year of solar generation (GG) at night (22:00-04:00);
            values higher than this tolerance limit indicate a meter or wiring fault.

    The 55 study houses are drawn from this cleaned pool.
    In 2012-13 dataset, 287 of 300 customers passed these checks.

    Args:
        tidy: Output DataFrame from load_ausgrid().

    Returns:
        list[int]: Customer IDs that pass all quality checks.
    """
    # Rules 1 & 2: check completeness and all-zero days using general consumption (GC)
    gc = tidy[tidy["category"] == "GC"]                     # filter only GC readings
    n_intervals = gc.groupby("customer")["kw"].count()      # no. of half-hour intervals per customer

    # Sum half-hourly kW per customer per day, multiply by 0.5 h = daily kWh
    day_kwh = gc.groupby(["customer", gc["timestamp"].dt.date])["kw"].sum() * 0.5

    # No. of days with readings per customer (level=0 == customer ID)
    n_days = day_kwh.groupby(level=0).size()

    # No. of days with zero consumption per customer
    zero_days = (day_kwh == 0).groupby(level=0).sum()

    # Rule 3: sum any solar generation (GG) at night (22:00-04:00) per customer
    gg = tidy[tidy["category"] == "GG"]
    hour = gg["timestamp"].dt.hour              # extract hour
    night_gg = gg[(hour >= 22) | (hour < 4)]    # filter only night-time GG readings
    night_kwh = night_gg.groupby("customer")["kw"].sum() * 0.5

    # Align night_kwh to the full customer list (customers with no night GG get 0 kWh)
    night_kwh = night_kwh.reindex(n_days.index, fill_value=0.0)

    # Return a boolean Series indicating which customers pass all checks
    okay = (
        (n_days == 365)
        & (n_intervals == 17520)
        & (zero_days == 0)
        & (night_kwh <= 1)   # no GG rows at all counts as 0 kWh
    )

    # Return the list of customer IDs that pass all quality checks and convert to list
    return okay[okay].index.tolist()