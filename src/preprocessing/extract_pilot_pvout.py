from pathlib import Path

import pandas as pd

# ---------------------------------------------------------
# 01A-64: Extract and validate pilot-location PVOUT values
# ---------------------------------------------------------

# Repository root
ROOT = Path(__file__).resolve().parents[2]

# Input produced from the GSA native pilot sampling work
INPUT = ROOT / "docs" / "limitations" / "evidence" / "native-pilot-samples.csv"

# Final processed output for 01A-64
OUTPUT = ROOT / "data" / "processed" / "pilot_pvout_values.csv"


def main(output=OUTPUT):
    """Rebuild the pilot PVOUT table from the native pilot samples (01A-64)."""
    print("Repository root:", ROOT)
    print("Input:", INPUT)

    # ---------------------------------------------------------
    # 1. Load native pilot samples
    # ---------------------------------------------------------

    df = pd.read_csv(INPUT)

    print("Input rows:", len(df))

    # ---------------------------------------------------------
    # 2. Keep only PVOUT annual + monthly layers
    # ---------------------------------------------------------

    pvout = df[df["layer"].astype(str).str.match(r"^PVOUT(?:_\d{2})?$")].copy()

    print("PVOUT rows:", len(pvout))

    # ---------------------------------------------------------
    # 3. Convert layer names to output column names
    # ---------------------------------------------------------

    pvout["period"] = pvout["layer"]

    pvout["period"] = pvout["period"].replace({"PVOUT": "pvout_annual"})

    for month in range(1, 13):
        pvout["period"] = pvout["period"].replace(
            {f"PVOUT_{month:02d}": f"pvout_m{month:02d}"}
        )

    # ---------------------------------------------------------
    # 4. Preserve location + raster-cell information
    # ---------------------------------------------------------

    base_cols = [
        "place",
        "preset",
        "query_lat",
        "query_lon",
        "unit",
        "row",
        "col",
        "cell_lat",
        "cell_lon",
    ]

    metadata = (
        pvout.sort_values(["place", "layer"])
        .groupby("place", as_index=False)
        .first()[base_cols]
    )

    # ---------------------------------------------------------
    # 5. Convert annual/monthly PVOUT values to columns
    # ---------------------------------------------------------

    values = pvout.pivot(index="place", columns="period", values="value").reset_index()

    # ---------------------------------------------------------
    # 6. Preserve NoData status
    # ---------------------------------------------------------

    status = (
        pvout.groupby("place")["status"]
        .apply(lambda x: "masked_nodata" if (x == "masked_nodata").any() else "value")
        .reset_index(name="status")
    )

    # ---------------------------------------------------------
    # 7. Build final pilot-location dataset
    # ---------------------------------------------------------

    result = metadata.merge(values, on="place", how="left")

    result = result.merge(status, on="place", how="left")

    value_cols = ["pvout_annual"] + [f"pvout_m{i:02d}" for i in range(1, 13)]

    # Make sure every expected PVOUT column exists
    for column in value_cols:
        if column not in result.columns:
            result[column] = pd.NA

    result = result[base_cols + value_cols + ["status"]]

    # ---------------------------------------------------------
    # 8. Save processed result
    # ---------------------------------------------------------

    output.parent.mkdir(parents=True, exist_ok=True)

    result.to_csv(output, index=False)

    # ---------------------------------------------------------
    # 9. Validation summary
    # ---------------------------------------------------------

    print("Pilot locations:", len(result))
    print("Output:", output)

    print("\nFirst 5 pilot locations:")
    print(result.head().to_string(index=False))

    print("\nNoData locations:")

    nodata = result[result["status"] == "masked_nodata"]

    if len(nodata) == 0:
        print("None")
    else:
        print(
            nodata[
                [
                    "place",
                    "query_lat",
                    "query_lon",
                    "status",
                ]
            ].to_string(index=False)
        )


if __name__ == "__main__":
    main()
