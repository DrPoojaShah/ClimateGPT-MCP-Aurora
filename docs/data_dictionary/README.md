# Data dictionary - Sprint 2 processed data (Global Solar Atlas)

Task [01A-79](https://daencapstone.myjetbrains.com/youtrack/issue/01A-79) - Data dictionary and processed Sprint 2 artefact. Version 2.1, September 2026. Owner: Bhuvan Sri Sai Damarla. Verifier: John Matthew Kope.

This folder documents every field of the processed records the Sprint 2 pipeline (task 01A-77) produces, the rules a consumer must apply when reading them, and where the files live. The records follow the generic output schema decided in [ADR 0002](../adr/0002-generic-output-schema.md) (task 01A-76); this dictionary does not define a schema of its own, it explains that one for the Global Solar Atlas source. It is the contract between the pipeline, the cleaning rules (Task 4.3), the MCP server skeleton (Task 5.2) and the Sprint 3 server work. If a field is not in `src/schema/output_record.py` it is not part of the contract.

Files in this folder:

- `README.md` (this file): layout, artefact list, reading rules that apply to every record
- `gsa_pvout_processed.md`: field-by-field definitions, the metadata block, the serialisations and the open items D1 to D6
- [`../limitations/gsa_pvout_limitations.md`](../limitations/gsa_pvout_limitations.md): the limitations record (Task 3.3, 01A-70) that these rules come from; read it before using any value

Coverage is enforced two ways: `src/preprocessing/check_dictionary_coverage.py` compares the field tables in `gsa_pvout_processed.md` with `FIELDS` in `src/schema/output_record.py` and fails on any difference, and, once processed files exist, checks that every column in every file is one of those fields; `tests/unit/test_processed_artefacts.py` runs both.

## 1. Repository and data layout

Data never enters git. The three stages are separate folders with one direction of flow: raw is read, never written; interim is disposable; processed is what consumers use.

| Stage | Path (git-ignored) | Contents | Written by | May be deleted |
|---|---|---|---|---|
| raw | `data/raw/gsa/` | the nine provider archives, unchanged, plus `SHA256SUMS.txt` | staging task (01A-60), manual re-pull only | never |
| interim | `data/interim/gsa/` | unzipped GeoTIFFs and any intermediate extracts the pipeline keeps between steps | pipeline (01A-77) | yes, regenerable |
| processed | `data/processed/gsa/` | the output records in the ADR 0002 serialisations, their metadata block, `README.txt` | pipeline final run | only by a new pipeline run |

The same three folders exist at the agreed storage locations: team VM `aurora` at `/srv/aurora/data/{raw,interim,processed}` (working copy) and SharePoint `Data > global-solar-atlas > {raw,interim,processed}` (backup). After the first validated run, checksums of everything under processed will be committed in `docs/provenance/processed_manifest.md` and `.json`, produced by `src/preprocessing/processed_manifest.py build`; a consumer verifies a copy with `... verify`.

The pilot files already under `data/processed/` on `main` (`pilot_locations.csv`, `pilot_pvout_values.csv`, `pilot_pvout_api_validation.csv`, task 01A-64) are the pilot validation set, not the Sprint 2 release, and are not covered by this dictionary.

## 2. Processed artefacts (Sprint 2 release)

Status: **pending the first full run of the 01A-77 pipeline.** No Sprint 2 processed file exists yet, so this table lists what the release contains and is completed (row counts, checksums) by `scripts/release_processed.sh` on the day the run happens. Until then criterion 2 of the task is open and this pull request says so.

| File (planned) | Contents | Form |
|---|---|---|
| `gsa_output_records.parquet` | every output record of the release: one record per layer per place or area | Parquet, metadata block in file metadata |
| `gsa_output_records.csv` + `gsa_output_records.metadata.json` | the same records for tools without Parquet support | CSV, header in schema order, plus sidecar metadata |
| `gsa_output_records.json` | the same records with the metadata block inline, for the server skeleton and the samples | JSON |
| `README.txt` | release note: pipeline commit, run date, record count, dataset_version, attribution | text |

Whatever names 01A-77 finally writes, the coverage check reads every CSV, Parquet and JSON file in the folder, so a renamed file is caught, not missed. Which places and areas the release covers (the pilot set, a country list, a grid) is a 01A-77 decision recorded in that task; this dictionary defines the record, not the place list.

## 3. Reading rules that apply to every record

These are the semantics the exit criteria ask for. Each rule names the limitation it implements and the schema field that carries it.

Availability and NoData (L1, L2). Read `status` before `value`. Only `status = available` records carry a number; for every other status `value` is null and `reason` says why, using the ADR reason codes: `outside_bounds` (north of the coverage edge or south of 60 S), `masked_in_bounds` (inside the raster but masked by the provider, for example Reykjavik and all of Iceland), `nonfinite`, `source_fill_value`, `no_valid_values` (an area where every cell was one of the above). Null is never 0, records are never dropped for being unavailable, and a value is never taken from a neighbouring cell silently. The temperature and elevation layers can be available where the solar layers are masked; each layer is its own record with its own status.

Temporal interpretation (L4). Every GSA value is a long-term average, not a measurement of any year and not a series: `temporal_interpretation` is `long_term_climatology` for the yearly layers and `monthly_climatology` for PVOUT_01 to PVOUT_12 (the average July, not July of any year, `month` = 7). `period_start` and `period_end` are null because there is no dated period; `period_description` gives the provider's regional averaging window (1994, 1999, 2005, 2007, 2018 or 2019 to 2025, release 2026). A consumer must not compute trends, must not present a value as current, and converts daily to yearly with 365.25. A question about a specific year, last week, today or a forecast is answered with `status = unsupported`, `reason = temporal_not_available`, never with the average.

Source and version (L8, L12). Every record carries `source_id` (`gsa`), `source_version` (`v2.2.68`), `source_product`, `dataset_version` (`gsa-v2.2.68-2026-05-06`) and `retrieved_at`. Everything else about the source, including the raw archive SHA-256 per layer, the licence and the attribution sentence, is in the metadata block keyed by `dataset_version`. The attribution sentence in the metadata block must travel with any value shown to a user. A new provider release is a new `dataset_version`, never an overwrite.

Aggregation and completeness (L3, L10, L11, L13). `data_basis` says how the value was produced: `cell_at_point`, `area_statistic`, `grid_cell` or `derived`. An `area_statistic` record also carries `statistic`, `aggregation_method`, `weighting`, and the counts `n_expected`, `n_valid`, `n_missing` with cell-count coverage `coverage = n_valid / n_expected` (not area coverage); `completeness` summarises it as `complete`, `partial` or `unavailable`. Statistics use valid cells only; NoData cells are never counted as 0 and never imputed; zero valid cells gives `status = unavailable`, `reason = no_valid_values`. No minimum coverage is built into the record (D6): the record reports coverage and the consumer decides. Consumers compare only records with the same `data_basis` and `layer`. ELE includes sea-floor depths (negative values) and must not be used as land elevation without a land mask.

Precision and uncertainty (L5, L6). The provider's regional irradiation accuracy estimates are not a universal PVOUT comparison threshold. `uncertainty_class` is nullable until its assignment rule is implemented (D3); `within_uncertainty` stays null until an applicable comparison method is agreed and validated. Do not classify two places as indistinguishable merely because their values differ by less than 4% or 5%. PVOUT is potential for a reference 1 kWp fixed, optimally tilted crystalline-silicon system, not measured installation output.

Identity. A record is identified by `record_id` within a `dataset_version`. Places are identified by coordinates (`query_lat`, `query_lon`, with `cell_lat`, `cell_lon` showing the cell actually read) or by `area_bbox`; the schema carries no place-name key, so a server that resolves names to coordinates keeps that mapping on its side and shows the coordinates it used.

Solar-only scope (L14). These records provide solar-resource evidence, not investment, agriculture or electrification decisions. Name the additional cost, grid, demand, policy, water, crop or land factors a question requires; do not rank such decisions from PVOUT alone.

## 4. Handoff

The processed-data handoff for the Sprint 2 MCP server skeleton and for Sprint 3 is `docs/handoff/sprint2_processed_handoff.md`: what to load, how to verify it, the rules above as code-level checks on the schema fields, the questions the data can and cannot answer, and the open items Sprint 3 inherits.

## 5. Known limitations

The processed records inherit the provider's limitations. Before using any value, read [`../limitations/gsa_pvout_limitations.md`](../limitations/gsa_pvout_limitations.md) (Task 3.3, 01A-70). In short: coverage is 60 S to 60 N (65 N only west of 40 E; Iceland absent); NoData is a null value with a status and a reason, never 0; the value is a long-term average over a regional window (1994-2025 to 2019-2025, provider release 2026), not a time series; irradiation uncertainty is region-specific and supplies no validated universal PVOUT comparison threshold; and PVOUT is the daily electricity of a reference 1 kWp fixed, optimally tilted crystalline-silicon PV system, in kWh/kWp/day.

## 6. Change control

The dictionary is versioned with the schema and the pipeline. A change to `FIELDS` in `src/schema/output_record.py`, or a pipeline change that writes a column not in `FIELDS`, fails the coverage check until this dictionary is updated in the same pull request. The version line at the top is bumped with each change and the change is listed here.

| Version | Date | Change |
|---|---|---|
| 1.0 | September 2026 | first draft, written as wide per-tier tables before the schema decision |
| 2.0 | September 2026 | rewritten to the ADR 0002 output record; coverage check now compares with `src/schema/output_record.py`; artefact list marked pending 01A-77; limitations record linked by relative path |

| 2.1 | September 2026 | matched schema types/nullability; strict release inventory and record checks; corrected comparison policy and completed main integration |

### Release acceptance remains pending

This PR supplies preparation tooling and documentation. It does not deliver the final 01A-77 processed dataset or complete 01A-79 criterion 2. After the validated pipeline run, record the actual pipeline commit and dataset version, publish the release at the agreed location, commit the generated manifests, and run verification on a separate consumer copy. Record those results in the handoff before closing the issue.

Release mode uses `check_dictionary_coverage --require-records`: it requires nonempty record files and checks every JSON record, CSV row width and Parquet field names. The default command supports schema-only development before the pipeline runs. Neither field coverage nor matching checksums validates scientific results; use the pipeline validation evidence and `validate_record` as well. Manifest verification rejects unexpected files. The release script writes the manifest and README but does not commit or push.


### Producer provenance when packaging a release

Set `PIPELINE_PROVENANCE` to a reviewed JSON file describing the actual producer
run, both for `processed_manifest build` and `scripts/release_processed.sh`:

```json
{
  "pipeline_commit": "FULL_ACTUAL_PRODUCER_COMMIT_HASH",
  "dataset_version": "ACTUAL_DATASET_VERSION",
  "generation_command": "ACTUAL_COMMAND_WITH_CONFIGURATION_OR_CONFIG_PATH_AND_HASH",
  "run_evidence": "REVIEWABLE_PRODUCER_RUN_LOG_LOCATION"
}
```

The placeholders intentionally fail the commit-hash check. Use the full 40- or
64-character hexadecimal producer commit, never the current packaging checkout
unless that is demonstrably the producer. Retain configuration and run logs;
record any dirty-source changes separately and resolve their identity before
release. These fields are declarations to review, not proof of execution.
The manifest and release note preserve them and separately record
`packaging_commit`. Missing/incomplete declarations stop before release writes.
If `PIPELINE_CMD` is supplied, it must exactly equal `generation_command`; the
script checks this before executing it. A command may invoke another checkout:
review its actual producer identity rather than inferring identity from cwd.

```sh
PIPELINE_PROVENANCE=/path/to/reviewed-producer-run.json \
  PROCESSED_DIR=/path/to/candidate bash scripts/release_processed.sh
```

This produces no real dataset on its own. Final 01A-77 validation, source lineage,
cross-format agreement and independent consumer-copy verification remain required.
