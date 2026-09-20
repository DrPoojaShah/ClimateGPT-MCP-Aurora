from pathlib import Path
import json
import urllib.request

import pandas as pd


# ---------------------------------------------------------
# 01A-64: Validate pilot PVOUT against GSA public LTA endpoint
# ---------------------------------------------------------

ROOT = Path(__file__).resolve().parents[2]

INPUT = ROOT / "data" / "processed" / "pilot_pvout_values.csv"

OUTPUT = (
    ROOT
    / "data"
    / "processed"
    / "pilot_pvout_api_validation.csv"
)

API_URL = "https://api.globalsolaratlas.info/data/lta?loc={},{}"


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


def main():

    print("Reading:", INPUT)

    df = pd.read_csv(INPUT)

    selected = df[
        df["place"].isin(VALIDATION_PLACES)
    ].copy()

    if len(selected) != len(VALIDATION_PLACES):
        found = set(selected["place"])
        missing = [
            p for p in VALIDATION_PLACES
            if p not in found
        ]
        raise ValueError(
            f"Missing validation places: {missing}"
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
            api_annual_kwh_kwp = float(
                api_json["annual"]["data"]["PVOUT_csi"]
          )

            # Convert annual energy yield to average daily PVOUT
            # so it is comparable with the raster's
            # kWh/kWp/day value.
            api_daily = api_annual_kwh_kwp / 365.0

            raster_daily = float(row["pvout_annual"])

            difference = api_daily - raster_daily
            absolute_difference = abs(difference)

            percent_difference = (
                absolute_difference / raster_daily * 100
                if raster_daily != 0
                else None
            )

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
                    "status": "validated",
                }
            )

            print(
                f"Raster: {raster_daily:.3f} kWh/kWp/day"
            )
            print(
                f"API annual: {api_annual_kwh_kwp:.3f} kWh/kWp/year"
            )
            print(
                f"API daily equivalent: {api_daily:.3f} kWh/kWp/day"
            )
            print(
                f"Difference: {difference:.4f}"
            )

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

    OUTPUT.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    result_df.to_csv(
        OUTPUT,
        index=False,
    )

    print("\n--------------------------------")
    print("Validation completed")
    print("--------------------------------")
    print(result_df.to_string(index=False))

    print("\nOutput:")
    print(OUTPUT)


if __name__ == "__main__":
    main()