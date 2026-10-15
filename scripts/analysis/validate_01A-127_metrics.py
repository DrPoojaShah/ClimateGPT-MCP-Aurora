"""01A-127: validate the three selected analytical metrics on real data.

Standard library only. Run from the repository root:

    python scripts/analysis/validate_01A-127_metrics.py

Inputs (all real; see docs/analysis/01A-127_analytical_metrics.md, section 7):
  docs/analysis/evidence/01A-127_inputs/gsa_pvout_records.csv
      verbatim copy of the Sprint 2 processed GSA release records (27 records, gsa-v2.2.68-2026-05-06,
      producer commit 36956ff, packaged 2026-10-03; see docs/provenance/processed_manifest.md)
  docs/analysis/evidence/01A-127_inputs/nasa_power_monthly_2015_2024_raw.txt
      NASA POWER Monthly and Annual API v2.10.0, community RE, 8 places, 2015-2024, retrieved 2026-10-07
      (one line per place|parameter: 130 values in API order, 13 per year, the 13th being the API's annual value)
  docs/analysis/evidence/01A-127_inputs/repo_seasonal_cycle_reference_8_places.csv
      independent reference: docs/eda/nasa_power/tables/seasonal_cycle_monthly_means_by_place.csv (01A-100, from daily data)

Outputs: docs/analysis/evidence/01A-127_validation.json and docs/analysis/evidence/01A-127_validation.md
"""

import argparse
import calendar
import csv
import json
import os
import statistics
from collections import defaultdict

ROOT = os.path.abspath(
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
)
ap = argparse.ArgumentParser()
ap.add_argument(
    "--gsa",
    default=os.path.join(
        ROOT, "docs", "analysis", "evidence", "01A-127_inputs", "gsa_pvout_records.csv"
    ),
)
ap.add_argument(
    "--inputs",
    default=os.path.join(ROOT, "docs", "analysis", "evidence", "01A-127_inputs"),
)
ap.add_argument("--out", default=os.path.join(ROOT, "docs", "analysis", "evidence"))
args = ap.parse_args()
GSA_PATH, D, OUT = args.gsa, args.inputs, args.out
os.makedirs(OUT, exist_ok=True)

UNC_RULE = 0.05  # ADR 0002 R-G10 / L5: the project's GSA comparison threshold (not a validated uncertainty)
MIN_YEARS_PER_MONTH = 3  # proposed D2 rule for M2
MIN_COVERAGE = 0.8  # proposed D2 rule for M2 (M3 uses MIN_YEARS_PER_PERIOD only)
MIN_YEARS_PER_PERIOD = 3  # proposed D2 rule for M3
UNITS = {"ALLSKY_SFC_SW_DWN": "kWh/m2/day", "T2M": "degC"}
NONNEG = {"ALLSKY_SFC_SW_DWN"}


def pct(x):
    """Relative difference as a signed percentage string; empty when not reported (Python 3.11-safe)."""
    return "" if x is None else "%+.1f %%" % (100 * x)


# ---------------------------------------------------------------- load data
gsa = {}
with open(GSA_PATH, newline="") as f:
    for r in csv.DictReader(f):
        gsa[r["record_id"]] = r

monthly = defaultdict(dict)  # (place, param) -> {(year, month): value}
annual_api = defaultdict(
    dict
)  # (place, param) -> {year: value from the API's YYYY13 key}
with open(os.path.join(D, "nasa_power_monthly_2015_2024_raw.txt")) as f:
    for line in f:
        key, vals = line.split(" ", 1)
        place, param = key.split("|")
        vals = [float(v) for v in vals.split()]
        assert len(vals) == 130
        i = 0
        for year in range(2015, 2025):
            for month in range(1, 14):
                v = vals[i]
                i += 1
                if v == -999:
                    v = None
                if month == 13:
                    annual_api[(place, param)][year] = v
                else:
                    monthly[(place, param)][(year, month)] = v

ref = defaultdict(dict)
with open(
    os.path.join(D, "repo_seasonal_cycle_reference_8_places.csv"), newline=""
) as f:
    for r in csv.DictReader(f):
        ref[(r["place"], "ALLSKY_SFC_SW_DWN")][int(r["month"])] = float(
            r["ALLSKY_SFC_SW_DWN"]
        )
        ref[(r["place"], "T2M")][int(r["month"])] = float(r["T2M"])

# ---------------------------------------------------------------- M1 location comparison (GSA)


def m1_compare(rid_a, rid_b):
    """A minus B on two GSA point records. Returns a comparison dict in ADR 0002 terms."""
    a, b = gsa[rid_a], gsa[rid_b]
    out = {
        "record_kind": "comparison",
        "source_id": "gsa",
        "layer": a["layer"],
        "unit": a["unit"],
        "data_basis": "derived",
        "statistic": "difference",
        "direction": "A minus B",
        "operands": [rid_a, rid_b],
        "temporal_interpretation": a["temporal_interpretation"],
        "dataset_version": a["dataset_version"],
    }
    # guards: both operands must be point records of the same source, layer, version, meaning and unit
    if a["record_kind"] != "point_value" or b["record_kind"] != "point_value":
        return {
            **out,
            "status": "error",
            "reason": "invalid_parameter",
            "value": None,
            "note": "operands must both be point_value records",
        }
    same = all(
        a[k] == b[k]
        for k in (
            "source_id",
            "layer",
            "dataset_version",
            "temporal_interpretation",
            "unit",
        )
    )
    if not same:
        return {
            **out,
            "status": "error",
            "reason": "invalid_parameter",
            "value": None,
            "note": "operands differ in source, layer, version, temporal meaning or unit",
        }
    for rec in (a, b):
        if rec["status"] != "available":
            return {
                **out,
                "status": "unavailable",
                "reason": rec["reason"],
                "value": None,
                "unavailable_operand": rec["record_id"],
                "within_uncertainty": None,
            }
    va, vb = float(a["value"]), float(b["value"])
    diff = va - vb
    rel = diff / vb
    return {
        **out,
        "status": "available",
        "reason": None,
        "value": round(diff, 4),
        "value_a": va,
        "value_b": vb,
        "relative_difference": round(rel, 4),
        "within_uncertainty": abs(diff) / vb < UNC_RULE,
    }


def m1_rank(rids):
    recs = [gsa[r] for r in rids]
    avail = [r for r in recs if r["status"] == "available"]
    unavailable = [
        {"record_id": r["record_id"], "reason": r["reason"]}
        for r in recs
        if r["status"] != "available"
    ]
    avail.sort(key=lambda r: -float(r["value"]))
    top = float(avail[0]["value"])
    rows = []
    for i, r in enumerate(avail, 1):
        v = float(r["value"])
        rows.append(
            {
                "rank": i,
                "record_id": r["record_id"],
                "value": round(v, 3),
                "difference_from_leader": round(v - top, 3),
                "within_uncertainty_of_leader": abs(v - top) / top < UNC_RULE,
            }
        )
    return {
        "statistic": "rank",
        "unit": avail[0]["unit"],
        "n_expected": len(recs),
        "n_valid": len(avail),
        "n_missing": len(unavailable),
        "coverage": round(len(avail) / len(recs), 4),
        "ranking": rows,
        "unavailable": unavailable,
    }


m1 = {
    "Q04 Fairfax vs Richmond": m1_compare(
        "gsa:PVOUT:fairfax-va-gmu", "gsa:PVOUT:richmond-va"
    ),
    "Q05 Phoenix vs Seattle": m1_compare(
        "gsa:PVOUT:phoenix-us", "gsa:PVOUT:seattle-us"
    ),
    "Q06 Madrid vs Nairobi": m1_compare(
        "gsa:PVOUT:madrid-spain", "gsa:PVOUT:nairobi-kenya"
    ),
    "Q28 Reykjavik vs Fairfax (unavailable operand)": m1_compare(
        "gsa:PVOUT:reykjavik-iceland", "gsa:PVOUT:fairfax-va-gmu"
    ),
    "guard: point vs area statistic": m1_compare(
        "gsa:PVOUT:fairfax-va-gmu", "gsa:PVOUT:virginia-bbox:mean"
    ),
    "ranking: 11 Virginia and DC places": m1_rank(
        [
            "gsa:PVOUT:virginia-beach-va",
            "gsa:PVOUT:norfolk-va",
            "gsa:PVOUT:richmond-va",
            "gsa:PVOUT:harrisonburg-va",
            "gsa:PVOUT:charlottesville-va",
            "gsa:PVOUT:blacksburg-va",
            "gsa:PVOUT:roanoke-va",
            "gsa:PVOUT:bristol-va",
            "gsa:PVOUT:arlington-va",
            "gsa:PVOUT:washington-dc",
            "gsa:PVOUT:fairfax-va-gmu",
        ]
    ),
}
# independent check against the ADR 0002 sample: Fairfax - Richmond = -0.126, within the 5 % rule
chk = m1["Q04 Fairfax vs Richmond"]
m1_checks = {
    "adr_sample_difference_-0.126": abs(chk["value"] - (-0.126)) < 0.0005,
    "adr_sample_within_uncertainty_true": chk["within_uncertainty"] is True,
    "unavailable_operand_gives_no_number": m1[
        "Q28 Reykjavik vs Fairfax (unavailable operand)"
    ]["value"]
    is None,
    # the guard is enforced inside m1_compare: the direct call must return error / invalid_parameter / null
    "mixed_record_kinds_rejected": (
        m1["guard: point vs area statistic"]["status"] == "error"
        and m1["guard: point vs area statistic"]["reason"] == "invalid_parameter"
        and m1["guard: point vs area statistic"]["value"] is None
    ),
}

# ---------------------------------------------------------------- M2 seasonal variability (NASA POWER, dated)


def m2_seasonal(place, param, y1, y2):
    vals = monthly[(place, param)]
    years = list(range(y1, y2 + 1))
    per_month = {k: [vals.get((y, k)) for y in years] for k in range(1, 13)}
    n_expected = 12 * len(years)
    n_valid = sum(1 for k in per_month for v in per_month[k] if v is not None)
    cov = n_valid / n_expected
    out = {
        "place": place,
        "parameter": param,
        "unit": UNITS[param],
        "period_start": f"{y1}-01-01",
        "period_end": f"{y2}-12-31",
        "temporal_interpretation": "historical_dated",
        "temporal_resolution": "monthly",
        "data_basis": "derived",
        "aggregation_method": "monthly climatological mean over the period; range = max minus min of the 12 means",
        "weighting": "unweighted",
        "n_expected": n_expected,
        "n_valid": n_valid,
        "n_missing": n_expected - n_valid,
        "coverage": round(cov, 4),
    }
    short = [
        k
        for k in per_month
        if sum(v is not None for v in per_month[k]) < MIN_YEARS_PER_MONTH
    ]
    if short or cov < MIN_COVERAGE:
        return {
            **out,
            "status": "insufficient_data",
            "reason": "too_few_periods" if short else "below_agreed_threshold",
            "value": None,
        }
    means = {
        k: statistics.fmean([v for v in per_month[k] if v is not None])
        for k in range(1, 13)
    }
    kmax = max(means, key=means.get)
    kmin = min(means, key=means.get)
    rng = means[kmax] - means[kmin]
    res = {
        **out,
        "status": "available",
        "reason": None,
        "monthly_means": {k: round(means[k], 4) for k in means},
        "max_month": kmax,
        "max_value": round(means[kmax], 4),
        "min_month": kmin,
        "min_value": round(means[kmin], 4),
        "seasonal_range": round(rng, 4),
    }
    if param in NONNEG and means[kmax] > 0:
        res["seasonal_ratio_min_over_max"] = round(means[kmin] / means[kmax], 4)
    else:
        res["seasonal_ratio_min_over_max"] = None
    return res


m2 = {}
m2_checks = {}
max_abs_dev = 0.0
for place in [
    "fairfax-va-gmu",
    "richmond-va",
    "phoenix-us",
    "seattle-us",
    "madrid-spain",
    "nairobi-kenya",
    "reykjavik-iceland",
    "calama-chile-atacama",
]:
    for param in ["ALLSKY_SFC_SW_DWN", "T2M"]:
        r = m2_seasonal(place, param, 2015, 2024)
        # independent check: 01A-100 monthly means computed from DAILY data (unweighted mean of days in each calendar month)
        devs = [
            abs(r["monthly_means"][k] - ref[(place, param)][k]) for k in range(1, 13)
        ]
        r["check_vs_01A-100_daily_based_means"] = {
            "max_abs_deviation": round(max(devs), 4),
            "ref_max_month": max(ref[(place, param)], key=ref[(place, param)].get),
            "ref_min_month": min(ref[(place, param)], key=ref[(place, param)].get),
            "same_extreme_months": (
                max(ref[(place, param)], key=ref[(place, param)].get) == r["max_month"]
                and min(ref[(place, param)], key=ref[(place, param)].get)
                == r["min_month"]
            ),
        }
        max_abs_dev = max(max_abs_dev, max(devs))
        m2[f"{place}|{param}"] = r
m2_checks["max_abs_deviation_from_01A-100_means"] = round(max_abs_dev, 4)
m2_checks["all_extreme_months_agree"] = all(
    v["check_vs_01A-100_daily_based_means"]["same_extreme_months"] for v in m2.values()
)
# insufficient-data path: pretend only 2022-2024 and knock out one month entirely
_backup = dict(monthly[("seattle-us", "T2M")])
for y in (2022, 2023, 2024):
    monthly[("seattle-us", "T2M")][(y, 7)] = None
m2_checks["insufficient_data_path"] = m2_seasonal("seattle-us", "T2M", 2022, 2024)
monthly[("seattle-us", "T2M")] = _backup

# ---------------------------------------------------------------- M3 historical period comparison (NASA POWER, dated)


def annual_mean(place, param, year):
    vals = monthly[(place, param)]
    months = [(k, vals.get((year, k))) for k in range(1, 13)]
    if any(v is None for _, v in months):
        return None  # a year with any missing month is not complete
    days = {
        k: calendar.monthrange(year, k)[1] for k in range(1, 13)
    }  # actual calendar days, leap-aware
    return sum(days[k] * v for k, v in months) / sum(days.values())


def m3_period_comparison(place, param, p1, p2):
    a1, a2 = p1
    b1, b2 = p2
    A1 = {y: annual_mean(place, param, y) for y in range(a1, a2 + 1)}
    A2 = {y: annual_mean(place, param, y) for y in range(b1, b2 + 1)}
    out = {
        "place": place,
        "parameter": param,
        "unit": UNITS[param],
        "period_1": f"{a1}-01-01..{a2}-12-31",
        "period_2": f"{b1}-01-01..{b2}-12-31",
        "temporal_interpretation": "historical_dated",
        "data_basis": "derived",
        "statistic": "difference",
        "direction": "period 2 minus period 1",
        "aggregation_method": "annual mean = calendar-day-weighted mean of the 12 monthly means (leap-aware); period mean = mean of complete years; difference of period means",
        "weighting": "day_weighted_calendar (proposed value; ADR 0002 currently lists day_weighted_365_25)",
        "n_expected": len(A1) + len(A2),
        "n_valid": sum(v is not None for v in list(A1.values()) + list(A2.values())),
    }
    out["n_missing"] = out["n_expected"] - out["n_valid"]
    out["coverage"] = round(out["n_valid"] / out["n_expected"], 4)
    v1 = [v for v in A1.values() if v is not None]
    v2 = [v for v in A2.values() if v is not None]
    if len(v1) < MIN_YEARS_PER_PERIOD or len(v2) < MIN_YEARS_PER_PERIOD:
        return {
            **out,
            "status": "insufficient_data",
            "reason": "too_few_periods",
            "value": None,
        }
    m1_, m2_ = statistics.fmean(v1), statistics.fmean(v2)
    allv = v1 + v2
    sd = statistics.stdev(allv)
    diff = m2_ - m1_
    res = {
        **out,
        "status": "available",
        "reason": None,
        "period_1_mean": round(m1_, 4),
        "period_2_mean": round(m2_, 4),
        "value": round(diff, 4),
        # relative change is reported for non-negative (ratio-scale) parameters only; not for degC
        "relative_difference": (
            round(diff / m1_, 4) if param in NONNEG and m1_ != 0 else None
        ),
        "interannual_sd_all_years": round(sd, 4),
        "interannual_cv_pct_all_years": (
            round(100 * sd / statistics.fmean(allv), 2) if param in NONNEG else None
        ),
        "difference_in_sd_units": round(abs(diff) / sd, 2) if sd > 0 else None,
        "annual_means": {
            y: (round(v, 4) if v is not None else None) for y, v in {**A1, **A2}.items()
        },
    }
    return res


m3 = {}
m3_checks = {}
max_annual_dev = 0.0
for place in [
    "fairfax-va-gmu",
    "richmond-va",
    "phoenix-us",
    "seattle-us",
    "madrid-spain",
    "nairobi-kenya",
    "reykjavik-iceland",
    "calama-chile-atacama",
]:
    for param in ["ALLSKY_SFC_SW_DWN", "T2M"]:
        r = m3_period_comparison(place, param, (2015, 2019), (2020, 2024))
        # independent check: our day-weighted annual mean vs the API's own annual value (key YYYY13)
        devs = {
            y: abs(r["annual_means"][y] - annual_api[(place, param)][y])
            for y in range(2015, 2025)
        }
        r["check_vs_api_annual_value"] = {
            "max_abs_deviation": round(max(devs.values()), 4)
        }
        max_annual_dev = max(max_annual_dev, max(devs.values()))
        m3[f"{place}|{param}"] = r
m3_checks["max_abs_deviation_annual_mean_vs_api"] = round(max_annual_dev, 4)
# independent check 2: interannual SD of annual irradiance 2015-2024 from the Sprint 2 analysis of DAILY data
# (docs/eda/nasa_power/tables/annual_means_daily_2015_2024_by_place.csv summarised in 01A-100; values as recorded there)
REF_SD = {
    "fairfax-va-gmu": 0.0814,
    "richmond-va": 0.0762,
    "phoenix-us": 0.0681,
    "seattle-us": 0.0873,
    "madrid-spain": 0.1309,
    "nairobi-kenya": 0.1379,
    "reykjavik-iceland": 0.0707,
    "calama-chile-atacama": 0.0654,
}
sd_dev = {
    p: abs(m3[f"{p}|ALLSKY_SFC_SW_DWN"]["interannual_sd_all_years"] - v)
    for p, v in REF_SD.items()
}
m3_checks["max_abs_deviation_interannual_sd_vs_01A-100"] = round(
    max(sd_dev.values()), 4
)
# Q21 form: recent window vs longer reference
m3["Q21 fairfax recent 2022-2024 vs reference 2015-2021|ALLSKY_SFC_SW_DWN"] = (
    m3_period_comparison(
        "fairfax-va-gmu", "ALLSKY_SFC_SW_DWN", (2015, 2021), (2022, 2024)
    )
)
m3_checks["insufficient_data_path"] = m3_period_comparison(
    "fairfax-va-gmu", "ALLSKY_SFC_SW_DWN", (2015, 2016), (2023, 2024)
)

# ---------------------------------------------------------------- write evidence
evidence = {
    "task": "01A-127",
    "generated_by": "scripts/analysis/validate_01A-127_metrics.py",
    "rules": {
        "uncertainty_rule": UNC_RULE,
        "min_years_per_month": MIN_YEARS_PER_MONTH,
        "min_coverage": MIN_COVERAGE,
        "min_years_per_period": MIN_YEARS_PER_PERIOD,
    },
    "inputs": {
        "gsa": "gsa_pvout_records.csv, dataset gsa-v2.2.68-2026-05-06, producer commit 36956ff, packaged 2026-10-03",
        "nasa_power": "POWER Monthly and Annual API v2.10.0, community RE, LST, sources SYN1DEG+MERRA2, fill -999, 8 places, 2015-2024, retrieved 2026-10-07T23:34Z",
        "reference": "docs/eda/nasa_power/tables/seasonal_cycle_monthly_means_by_place.csv (01A-100)",
    },
    "M1_location_comparison": {"results": m1, "checks": m1_checks},
    "M2_seasonal_variability": {"results": m2, "checks": m2_checks},
    "M3_period_comparison": {"results": m3, "checks": m3_checks},
}
with open(os.path.join(OUT, "01A-127_validation.json"), "w") as f:
    json.dump(evidence, f, indent=1, default=str)
    f.write("\n")

# markdown summary
L = []
L.append(
    "# 01A-127 validation evidence (generated by scripts/analysis/validate_01A-127_metrics.py)\n"
)
L.append("## M1 Location comparison and ranking (GSA PVOUT, long-term)\n")
L.append(
    "| Case | A | B | A − B (kWh/kWp/day) | Relative | within_uncertainty (5 %) | Status / reason |\n|---|---|---|---|---|---|---|"
)
for k, r in m1.items():
    if "ranking" in r:
        continue
    L.append(
        f"| {k} | {r.get('value_a','')} | {r.get('value_b','')} | {r['value'] if r['value'] is not None else 'null'} | "
        f"{pct(r.get('relative_difference'))} | {r.get('within_uncertainty')} | {r['status']} / {r['reason'] or ''} |"
    )
rk = m1["ranking: 11 Virginia and DC places"]
L.append(
    f"\nRanking of {rk['n_expected']} Virginia and DC points ({rk['n_valid']} valid, coverage {rk['coverage']}):\n"
)
L.append(
    "| Rank | Record | PVOUT | Δ from leader | within 5 % of leader |\n|---|---|---|---|---|"
)
for row in rk["ranking"]:
    L.append(
        f"| {row['rank']} | {row['record_id']} | {row['value']} | {row['difference_from_leader']:+.3f} | {row['within_uncertainty_of_leader']} |"
    )
L.append(f"\nChecks: {json.dumps(m1_checks)}\n")
L.append("## M2 Seasonal variability (NASA POWER monthly, 2015-2024)\n")
L.append(
    "| Place | Parameter | Max month (value) | Min month (value) | Range | Ratio min/max | Coverage | Max dev. vs 01A-100 daily-based means | Extreme months agree |\n|---|---|---|---|---|---|---|---|---|"
)
for k, r in m2.items():
    c = r["check_vs_01A-100_daily_based_means"]
    L.append(
        f"| {r['place']} | {r['parameter']} | {r['max_month']} ({r['max_value']}) | {r['min_month']} ({r['min_value']}) | {r['seasonal_range']} {r['unit']} | "
        f"{r['seasonal_ratio_min_over_max'] if r['seasonal_ratio_min_over_max'] is not None else 'n/a'} | {r['coverage']} | {c['max_abs_deviation']} | {c['same_extreme_months']} |"
    )
L.append(
    f"\nChecks: max deviation {m2_checks['max_abs_deviation_from_01A-100_means']}; extreme months agree in all 16 cases: {m2_checks['all_extreme_months_agree']}; "
    f"insufficient-data path returns status `{m2_checks['insufficient_data_path']['status']}` / `{m2_checks['insufficient_data_path']['reason']}` with value null.\n"
)
L.append("## M3 Historical period comparison (NASA POWER, 2015-2019 vs 2020-2024)\n")
L.append(
    "| Place | Parameter | Period 1 mean | Period 2 mean | P2 − P1 | Relative | Interannual SD (all 10 years) | |Δ| in SD units | Max dev. of annual mean vs API annual |\n|---|---|---|---|---|---|---|---|---|"
)
for k, r in m3.items():
    if k.startswith("Q21"):
        continue
    L.append(
        f"| {r['place']} | {r['parameter']} | {r['period_1_mean']} | {r['period_2_mean']} | {r['value']:+.4f} {r['unit']} | "
        f"{pct(r['relative_difference'])} | {r['interannual_sd_all_years']} | {r['difference_in_sd_units']} | {r['check_vs_api_annual_value']['max_abs_deviation']} |"
    )
q = m3["Q21 fairfax recent 2022-2024 vs reference 2015-2021|ALLSKY_SFC_SW_DWN"]
L.append(
    f"\nQ21 form, Fairfax irradiance, recent 2022-2024 vs reference 2015-2021: {q['period_2_mean']} vs {q['period_1_mean']} kWh/m2/day, "
    f"difference {q['value']:+.4f} ({100*q['relative_difference']:+.1f} %), {q['difference_in_sd_units']} SD units.\n"
)
L.append(
    f"Checks: max deviation of day-weighted annual means from the API's own annual value {m3_checks['max_abs_deviation_annual_mean_vs_api']}; "
    f"max deviation of the interannual SD of irradiance from the Sprint 2 daily-data analysis {m3_checks['max_abs_deviation_interannual_sd_vs_01A-100']}; "
    f"insufficient-data path (2 years per period) returns `{m3_checks['insufficient_data_path']['status']}` / `{m3_checks['insufficient_data_path']['reason']}`.\n"
)
with open(os.path.join(OUT, "01A-127_validation.md"), "w") as f:
    f.write("\n".join(L) + "\n")
print("\n".join(L))
