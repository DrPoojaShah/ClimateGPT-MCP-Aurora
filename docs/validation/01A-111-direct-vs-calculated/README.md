# 01A-111 - Direct versus calculated output metadata

| | |
|---|---|
| User story | 01A-108 - Operationalize NASA POWER for Sprint 3 MCP Access |
| Task | 01A-111 - Verify Direct-versus-Calculated Output Metadata |
| Owner | Pooja Shah |
| Reviewer | Matthew Kope, 2026-10-06 (review on PR #58) |
| Verified on | 2026-10-06, `main` at `974f3f9` |
| Result | PASS for every real output; one schema gap found (section 5) |

## 1. Why this task exists

On 6 October 2026 the partner asked which returned values come straight from
the source dataset and which are calculated by Team Aurora. The output record
(ADR-0002) already carries this in two fields. This task checks that the real
outputs fill those fields correctly, and prepares examples for the next
partner meeting.

## 2. How a record says "direct" or "calculated"

| `data_basis` | Meaning | Direct or calculated | Aggregation fields |
|---|---|---|---|
| `cell_at_point` | Value of the one GSA raster cell that contains the requested point | Direct | all null |
| `grid_cell` | Value NASA POWER returned for the grid cell at the requested point | Direct | all null |
| `area_statistic` | Statistic that Team Aurora calculated over many source cells | Calculated | all populated |
| `derived` | Value that Team Aurora calculated from other records (for example a difference) | Calculated | `statistic`, `operands` |

Aggregation fields: `statistic`, `aggregation_method`, `weighting`,
`n_expected`, `n_valid`, `n_missing`, `coverage`, `completeness`.

A direct value is never changed by Team Aurora: no rounding, no unit
conversion, no interpolation between cells.

## 3. What was checked

The script `scripts/validation/check_direct_vs_calculated.py` started the MCP
server over stdio, called the tools as an MCP client, and checked every
response. NASA POWER records were built from the stored dataset by the update
workflow's own `to_output_record` function.

| Output | Count | `data_basis` | Aggregation fields | Extra check |
|---|---|---|---|---|
| GSA point (`get_gsa_pilot_pvout`) | 26 (25 available, 1 unavailable) | `cell_at_point` on all 26 | null on all 26 | 25 values and cell centres equal the raw raster extraction (01A-64) |
| GSA area (`get_gsa_area_statistic`) | 1 | `area_statistic` | populated | `n_valid + n_missing = n_expected`; `coverage = n_valid / n_expected` |
| NASA POWER daily records | 6,916 (6,382 available) | `grid_cell` on all | null on all | value is null only when the status is not `available` |

All 6,943 records also passed `validate_record`. The full result is in
`evidence.json` (result `PASS`, no findings).

Limits of this check:

- The server ran locally, not on the Aurora VM. It served the validated
  snapshot `tests/fixtures/mcp/gsa_pvout_records_snapshot.json`, the pinned
  copy of the 01A-78 release.
- NASA POWER records are not served by an MCP tool yet (T9). They were checked
  as output records, not as MCP responses.
- The NASA POWER dataset is the 01A-99 run of 1 October 2026
  (`nasa-power-daily-20260927-r20261001T003104976058Z`), which is kept locally
  and is not in the repository.

## 4. Examples for the partner presentation

### Direct value from GSA

Question: "What is the long-term solar PV potential at Fairfax, VA?"

| Field | Value |
|---|---|
| `value`, `unit` | 4.010000228881836 kWh/kWp/day |
| `data_basis` | `cell_at_point` |
| `aggregation_method` | null |
| Requested point | 38.8304, -77.3078 |
| Cell used | 38.829167, -77.304167 (30 arc-second cell) |
| `source_version` | GSA v2.2.68 |
| `temporal_interpretation` | `long_term_climatology` |

The number is the value stored in one cell of the GSA raster. Team Aurora only
looked it up.

### Calculated value from GSA

Question: "What is the average solar PV potential across Virginia?"

| Field | Value |
|---|---|
| `value`, `unit` | 3.927606536281169 kWh/kWp/day |
| `data_basis` | `area_statistic` |
| `statistic` | `mean` |
| `aggregation_method` | `mean of valid cells; NoData excluded` |
| `weighting` | `unweighted` |
| `n_expected` / `n_valid` / `n_missing` | 355,212 / 345,750 / 9,462 |
| `coverage`, `completeness` | 0.9734, `partial` |
| `area_bbox` | -83.6754, 36.5407, -75.2422, 39.466 |

GSA does not publish this number. Team Aurora calculated it from 345,750
cells, and the record says how and from how many cells.

### Direct value from NASA POWER

Question: "How much solar radiation reached Fairfax, VA on 1 September 2026?"

| Field | Value |
|---|---|
| `value`, `unit` | 5.5164 kWh/m2/day |
| `layer` | `ALLSKY_SFC_SW_DWN` |
| `data_basis` | `grid_cell` |
| `aggregation_method` | null |
| `resolution_arcsec` | 3600 (1 degree grid) |
| `source_version` | POWER API v2.10.0 |
| `temporal_interpretation` | `recent_provisional` |

The number is exactly what the NASA POWER API returned for that day.

### One-line answer for the slide

> A value is direct when `data_basis` is `cell_at_point` or `grid_cell`, and
> calculated when it is `area_statistic` or `derived`. Every calculated value
> also states its method and how many source cells it used.

## 5. Findings and follow-up

1. **Real outputs are consistent.** Every real record sets `data_basis` and
   the aggregation fields correctly. No fix is needed before the meeting.
2. **The schema validator does not enforce the pairing.** `validate_record`
   accepts a `point_value` with `data_basis = derived`, a `point_value` that
   carries an `aggregation_method`, an `area_statistic` with
   `data_basis = cell_at_point`, and a `comparison` with no
   `aggregation_method`. Today the producers set the fields correctly, but
   nothing stops a new tool (T9, T18) from mislabelling a value.
   Recommendation: add a rule that ties `record_kind`, `data_basis` and the
   aggregation fields together, with tests, before T18 is implemented. This
   changes a shared contract, so it needs team agreement and its own task.
3. **Comparison records are not produced by any real tool yet.** They exist
   only in the schema sample and in test fixtures, and those two disagree: the
   sample sets `aggregation_method` to `A minus B`; the fixture
   `tests/fixtures/mcp/gsa_response_cases.json` leaves it null. T17 and T18
   should decide one convention.
4. **No calculated NASA POWER output exists yet.** The calculated example
   above is GSA only. A calculated NASA POWER example depends on T18.
5. **Not a defect:** the 01A-64 CSV stores 16 significant digits, so one value
   (Bristol, VA) differs from the served record in the last digit
   (about 1e-15). The check uses a tolerance of 1e-12.

## 6. How to reproduce

From the repository root, in the MCP environment (`requirements-mcp.txt`):

```bash
python scripts/validation/check_direct_vs_calculated.py --out evidence.json
```

The script exits with 0 when every check passes and 1 otherwise. It needs a
local NASA POWER store at `data/processed/nasa_power`; use `--nasa-store` for
another location. On a first run the store does not exist yet, so create it
with a start date:

```bash
python -m src.preprocessing.nasa_power_update --initial-start 20260901
```

The NASA POWER record counts depend on the date range and on the day the data
is pulled, so they will differ from `evidence.json`. Only the two GSA examples
are expected to match `evidence.json` exactly.

## 7. Exit criteria

| Exit criterion | Status | Evidence |
|---|---|---|
| Direct example verified | Met | Sections 3 and 4; 26 GSA points, 6,916 NASA POWER records |
| Calculated/aggregated example verified | Met | Sections 3 and 4; Virginia area mean |
| Metadata populated consistently | Met for real outputs | Section 3; schema gap recorded in section 5 |
| Presentation evidence prepared | Met | Section 4 |
| Independent verification completed | Met | Rerun by Matthew Kope on a fresh NASA POWER store (16,120 records): PASS, no findings; review comment on PR #58 |
