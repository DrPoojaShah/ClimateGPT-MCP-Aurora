import json
import math
import os
import sys
import tempfile
import urllib.request
from pathlib import Path

import pandas as pd

# ---------------------------------------------------------
# 01A-64: Validate pilot PVOUT against GSA public LTA endpoint
# ---------------------------------------------------------

ROOT = Path(__file__).resolve().parents[2]

INPUT = ROOT / "data" / "processed" / "pilot_pvout_values.csv"

OUTPUT = ROOT / "data" / "processed" / "pilot_pvout_api_validation.csv"

API_URL = "https://api.globalsolaratlas.info/data/lta?loc={},{}"

# A place passes when the API daily value is within this many percent of the
# raster value (the 30 September 2026 run differed by less than 0.08%).
TOLERANCE_PERCENT = 1.0


# Five geographically varied pilot locations
VALIDATION_PLACES = [
    "Fairfax, VA (GMU)",
    "Phoenix, US",
    "Nairobi, Kenya",
    "Madrid, Spain",
    "Sydney, Australia",
]


def get_gsa_data(lat, lon):
    url = API_URL.format(lat, lon)

    request = urllib.request.Request(
        url,
        headers={"User-Agent": "Mozilla/5.0"},
    )

    with urllib.request.urlopen(request, timeout=30) as response:
        return json.loads(response.read().decode("utf-8")), url


def status_for(percent_difference):
    """Return "validated" only when the difference is within tolerance."""
    if (
        percent_difference is None
        or not math.isfinite(percent_difference)
        or percent_difference > TOLERANCE_PERCENT
    ):
        return "outside_tolerance"
    return "validated"


def main():

    print("Reading:", INPUT)

    df = pd.read_csv(INPUT)

    selected = df[df["place"].isin(VALIDATION_PLACES)].copy()

    counts = selected["place"].value_counts()
    missing = [p for p in VALIDATION_PLACES if p not in counts.index]
    repeated = sorted(counts[counts > 1].index)
    if missing or repeated:
        raise ValueError(
            f"Need exactly one row per validation place; missing {missing}, "
            f"repeated {repeated}"
        )

    results = []

    for _, row in selected.iterrows():

        place = row["place"]
        lat = row["query_lat"]
        lon = row["query_lon"]

        print(f"\nChecking {place}...")
        print(f"Coordinates: {lat}, {lon}")

        try:
            api_json, api_url = get_gsa_data(lat, lon)

            # Annual PVOUT returned by the GSA endpoint
            api_annual_kwh_kwp = float(api_json["annual"]["data"]["PVOUT_csi"])

            # Convert annual energy yield to average daily PVOUT
            # so it is comparable with the raster's
            # kWh/kWp/day value.
            api_daily = api_annual_kwh_kwp / 365.0

            raster_daily = float(row["pvout_annual"])
            if not math.isfinite(raster_daily) or raster_daily <= 0:
                raise ValueError(
                    f"raster value is not a positive number: {raster_daily}"
                )

            difference = api_daily - raster_daily
            absolute_difference = abs(difference)

            percent_difference = absolute_difference / raster_daily * 100

            results.append(
                {
                    "place": place,
                    "query_lat": lat,
                    "query_lon": lon,
                    "raster_pvout_kwh_kwp_day": raster_daily,
                    "api_pvout_kwh_kwp_year": api_annual_kwh_kwp,
                    "api_pvout_kwh_kwp_day": api_daily,
                    "difference_kwh_kwp_day": difference,
                    "absolute_difference": absolute_difference,
                    "percent_difference": percent_difference,
                    "api_url": api_url,
                    "status": status_for(percent_difference),
                }
            )

            print(f"Raster: {raster_daily:.3f} kWh/kWp/day")
            print(f"API annual: {api_annual_kwh_kwp:.3f} kWh/kWp/year")
            print(f"API daily equivalent: {api_daily:.3f} kWh/kWp/day")
            print(f"Difference: {difference:.4f}")

        except Exception as exc:

            print("ERROR:", exc)

            results.append(
                {
                    "place": place,
                    "query_lat": lat,
                    "query_lon": lon,
                    "raster_pvout_kwh_kwp_day": row["pvout_annual"],
                    "api_pvout_kwh_kwp_year": None,
                    "api_pvout_kwh_kwp_day": None,
                    "difference_kwh_kwp_day": None,
                    "absolute_difference": None,
                    "percent_difference": None,
                    "api_url": API_URL.format(lat, lon),
                    "status": f"error: {exc}",
                }
            )

    result_df = pd.DataFrame(results)

    print("\n--------------------------------")
    print(result_df.to_string(index=False))

    failed = result_df[result_df["status"] != "validated"]
    if not failed.empty:
        # Keep the last good output; a failed run must not replace it.
        print(f"\nValidation FAILED for {len(failed)} place(s); {OUTPUT} unchanged.")
        return 1

    # Write beside the target and swap in only a complete file.
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    handle, temporary = tempfile.mkstemp(dir=OUTPUT.parent, suffix=".tmp")
    os.close(handle)
    try:
        result_df.to_csv(temporary, index=False)
        # Keep the permissions the published file had (mkstemp makes it 0600).
        if OUTPUT.exists():
            mode = OUTPUT.stat().st_mode & 0o777
        else:
            umask = os.umask(0)
            os.umask(umask)
            mode = 0o666 & ~umask
        os.chmod(temporary, mode)
        os.replace(temporary, OUTPUT)
    finally:
        if os.path.exists(temporary):
            os.remove(temporary)
    print("\nValidation passed for every place.")
    print("Output:", OUTPUT)
    return 0


if __name__ == "__main__":
    sys.exit(main())
