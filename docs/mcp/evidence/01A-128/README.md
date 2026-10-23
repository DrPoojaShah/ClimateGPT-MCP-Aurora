# 01A-128 evidence: analysis tools over the real stdio transport

Captured 22 October 2026 with `scripts/analysis/capture_01A-128_evidence.py`, which starts `src.mcp.server` as a subprocess, connects through the MCP stdio transport, lists the tools and calls the two analysis tools five times. One JSON file per call holds the request, the raw `structured_content` and the run label.

## Command

```
python scripts/analysis/capture_01A-128_evidence.py \
    --store <store> \
    --label "sandbox store published by the 01A-116 updater from the NASA POWER Daily API (v2.10.1) on 2026-10-22; not the VM published store"
```

Code: branch `01A-128-analytical-responses` at c1f416a (the `commit` field in the JSON files reads `unknown` because the capture ran in a checkout without git history; every source file of that checkout was verified byte-for-byte against c1f416a).

## Store used, and how it differs from the VM store

The capture did not run on the Aurora VM. The store was published in the sandbox by the team's own updater (`src/preprocessing/nasa_power_update.py`, task 01A-116: validation, publication and pointer unchanged) from ten NASA POWER Daily API responses for Fairfax, VA (GMU), one per calendar year 2015-2024, all seven public parameters, community RE, LST, retrieved 22 October 2026 (API v2.10.1; sources MERRA2, SYN1DEG, POWER). `store_build_run.json` is the updater's run record: every request URL, HTTP status, byte count and SHA-256 of the response, the validation result and the published version.

| | Sandbox store (this capture) | VM published store (`/srv/team-aurora/data/nasa_power_sprint3`) |
|---|---|---|
| dataset_version | nasa-power-daily-20241231-r20261022T173759068056Z | the Sprint 3 version with the daily auto-update |
| places | Fairfax, VA (GMU) only | all pilot places |
| days | 2015-01-01 to 2024-12-31 (3,653 per parameter, none unavailable, none provisional) | 2001-01-01 onwards |
| API version at retrieval | v2.10.1 | v2.10.0 |
| rows | 25,571 | about 1.7 million |

The reviewer ran the same script against the VM published store at 30c784f and c1f416a (PR #87 review of 21-22 October); the numbers below are copied from that review.

## Results against the 01A-127 targets and the VM run

| Check | This capture | VM published store (review) | 01A-127 target | Result |
|---|---|---|---|---|
| Fairfax all-sky irradiance, 2015-2019 period mean | 4.12679 kWh/m2/day | 4.12679 | 4.1268 | pass |
| Fairfax all-sky irradiance, 2020-2024 period mean | 4.16859 kWh/m2/day | 4.16859 | 4.1686 | pass |
| Difference, period 2 minus period 1 | +0.04180 kWh/m2/day (+1.0 %) | +0.04180 | +0.0418 (+1.0 %) | pass |
| Year-to-year spread (all 10 complete years) | 0.0814 kWh/m2/day; difference = 0.51 of spread | | 0.0814; 0.51 | pass |
| Fairfax mean temperature, difference | +0.664 degC, no percentage | +0.664, no % | +0.66, no % | pass |
| Seasonal cycle, all-sky irradiance 2015-2024 | highest June, lowest December, range 4.378 kWh/m2/day, ratio 0.30, coverage 1.0, 13 records | | | records validated |
| Seasonal cycle, mean temperature 2015-2024 | highest July, lowest January, range 26.2 degC, no ratio, 13 records | | | records validated |
| Too few years (2015-2016 vs 2023-2024, negative) | all three records `insufficient_data` / `too_few_periods`, `value: null`, counts 2 of 2 kept | same | no number | pass |

Every record returned carries `data_basis: derived`, the aggregation method text, counts and coverage, `weighting: day_weighted_calendar` on the period means, the two period-mean record ids as `operands` on the comparison record, and the limitations list; all records passed `validate_record` inside the server before being returned.

## Files

- `seasonal-cycle-fairfax-irradiance-2015-2024.json`
- `seasonal-cycle-fairfax-temperature-2015-2024.json`
- `period-comparison-fairfax-irradiance-2015-2019-vs-2020-2024.json`
- `period-comparison-fairfax-temperature-2015-2019-vs-2020-2024.json`
- `period-comparison-fairfax-too-few-years.json`
- `store_build_run.json` (updater run record for the sandbox store)
