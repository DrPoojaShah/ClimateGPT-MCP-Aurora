# Global Solar Atlas source-update and versioning workflow

Task [01A-93](https://daencapstone.myjetbrains.com/youtrack/issue/01A-93) - Implement and test the GSA source-update and versioning workflow (subtask of 01A-75). Owner: Bhuvan Sri Sai Damarla. Version 1.0, October 2026.

This document describes how the team finds out whether the Global Solar Atlas (GSA) has published new data, and how a newer release is acquired, checked, processed and made available without replacing the release that is already validated. The provider has no refresh schedule, so nothing here assumes one: the check is run on request, and when nothing has changed nothing happens.

Related work: raw staging and the raw manifest (01A-60), the update workflow that downloads and validates candidate archives (01A-98, pull request #56, in review), the raster pipeline (01A-77), the independent validation (01A-78), and the processed release, data dictionary and checksum manifest (01A-79). NASA POWER has its own update program (01A-99, `docs/updates/01A-99-nasa-power-data-update-workflow.md`) and is not covered here.

## 1. What is recorded about the current release

| What | Where (machine-readable) | Current value |
|---|---|---|
| Provider model version | `docs/provenance/gsa_manifest.json`, `provider.model_version` | v2.2.68 (May 2026 release, period ending 2025) |
| Provider file date, size and SHA-256 of each of the nine archives | `docs/provenance/gsa_manifest.json`, `layers.<id>` | yearly PVOUT: 2026-05-06, 361,720,317 bytes, `97a206a0...4852eb` |
| Dataset version of the processed records | every record (`dataset_version`) and the run manifest | `gsa-v2.2.68-2026-05-06` |
| Source checksum verified by the pipeline | `data/processed/gsa/gsa_pvout_records.run.json`, `source_sha256_verified` | same as the raw manifest |
| Files, sizes and checksums of the processed release | `docs/provenance/processed_manifest.json` | six files |
| Every release installed so far | `docs/provenance/gsa_release_history.json` | one release |

The dataset version follows one rule: `gsa-<model version>-<provider file date>`. A new provider release therefore always produces a new dataset version, and records of two releases can never share one.

## 2. The update check

```
python -m src.preprocessing.gsa_versioning check
```

The command downloads the provider's download list (`https://api.globalsolaratlas.info/download/World`, a few kilobytes) and compares, for each of the nine validated layers, the file name, the file size and the provider file date with the raw manifest. It also checks that the pipeline's built-in source identity (`GSA_SOURCE_VERSION`, `GSA_DATASET_VERSION`, `GSA_SOURCE_SHA256` in `src/preprocessing/raster_pipeline.py`) agrees with the manifest. It reads only; it never downloads an archive and never writes a tracked file. `--provider-list <file>` runs the same comparison against a saved copy of the list, and `--json-out <file>` writes the result as evidence.

| Result | Exit code | Meaning and next step |
|---|---|---|
| `NO CHANGE` | 0 | Every validated archive is still offered with the same size and date. Nothing is downloaded; the current release stays active. |
| `CHANGE DETECTED` | 2 | At least one archive changed size or date, disappeared, or a new GeoTIFF archive appeared. Follow Section 4. The current release stays active until a new one passes every step. |
| `ERROR` | 1 | The list could not be read, or the pipeline does not match the manifest. Nothing is changed. |

A date-only change is reported as a change, because only the file content can show whether the data is new: Section 4 step 2 compares the SHA-256 and stops there if the content is identical. The 01A-98 workflow adds a stored acknowledgement so the same date-only change is not downloaded again on every check.

## 3. When nothing has changed

Nothing is replaced at either level:

- Raw: the check reports `NO CHANGE` and downloads nothing.
- Processed: if the pipeline is run again on the same source, `scripts/release_processed.sh` asks `gsa_versioning publish` to compare the new output with the current release. Identical records give `NO CHANGE` and the script stops before touching the release folder, the manifest or the release note.

Both cases are covered by unit tests (Section 8) and were shown on the real data (Section 9).

## 4. New-version workflow

Each stage must pass before the next starts. The validated raw archives in `data/raw/gsa/` and on SharePoint `raw/`, and the validated release in `data/processed/gsa/`, are not touched until stage 6.

| Stage | What is done | Command or tool | Task | Passes when | On failure |
|---|---|---|---|---|---|
| 1. Acquire | Download only the changed archive(s) into a separate candidate folder, never into `data/raw/gsa/` | `GSA_RAW_DIR=data/interim/gsa_candidate python -m src.preprocessing.acquire_gsa download --layer PVOUT_LTAy`, or the 01A-98 workflow (`gsa_update_workflow --apply`) | 01A-60, 01A-98 | The file is complete and its size matches the provider list | Delete the candidate folder; the validated release is unchanged |
| 2. Checksum | Compute the candidate's SHA-256 and compare it with the raw manifest | `sha256sum`, or `acquire_gsa verify` against a manifest on the update branch | 01A-60, 01A-98 | The checksum differs from the manifest (new content) | Same checksum: the content is unchanged, record the check and stop |
| 3. Structural validation | Open every GeoTIFF in the archive: coordinate system, grid size, resolution, bounds, NoData value | `GSA_RAW_DIR=data/interim/gsa_candidate python -m src.preprocessing.acquire_gsa inspect --layer PVOUT_LTAy`; zip integrity and inventory in 01A-98 | 01A-60, 01A-98 | EPSG:4326, 30 arc-seconds, 60 S to 65 N, NaN NoData, readable | Reject the candidate; report to the team |
| 4. Preprocessing | On a new branch, record the new release in the raw manifest, update the pipeline's source identity to match, and run the pipeline in a separate working copy (not the server's) | `acquire_gsa import-sums` or `checksum`; edit `GSA_SOURCE_VERSION`, `GSA_DATASET_VERSION`, `GSA_SOURCE_SHA256`; `gsa_versioning check` must show no pipeline problem; `python -m src.preprocessing.raster_pipeline` | 01A-77 | The run manifest shows the new source checksum and the new dataset version | Fix on the branch; nothing has been replaced |
| 5. Quality validation | Validate the new output against independent reads of the new raster, and audit the raster | `src/validation/pipeline_delivery.py` (`validate_delivery`), `python -m src.preprocessing.audit_gsa_quality`, `check_dictionary_coverage --require-records` | 01A-78, 01A-68, 01A-79 | Every check passes | Do not package; open an issue |
| 6. Versioned processed artefact | Package the release. Before the release folder is replaced, the current release and its committed manifest are copied to `data/processed/gsa_releases/<dataset_version>/` and verified | `bash scripts/release_processed.sh` (calls `gsa_versioning publish`, `processed_manifest build` and `verify`, `gsa_versioning record`) | 01A-79, 01A-93 | `ALL PASS`; the history lists the new release with the archived previous one | `REFUSED` or a failed verify: the current release stays installed |
| 7. Downstream availability | Commit the raw manifest, pipeline identity, processed manifest and history in one pull request; after review, upload the new release to SharePoint `processed/gsa/` and the archived one to `processed/gsa_releases/<dataset_version>/`; point the server at the verified release | pull request; `GSA_RECORDS_PATH=data/processed/gsa/gsa_pvout_records.json`; `gsa_versioning trace <record_id>` | 01A-81, 01A-82 owners | The reviewer verifies a separate copy (`processed_manifest verify`) and a trace passes | Keep serving the previous release |

## 5. No silent overwrite

Raw archives:

- `acquire_gsa download` never overwrites an existing file unless `--force` is given, and candidates are downloaded into a separate folder (stage 1).
- A new release is uploaded to a new SharePoint folder; the validated archives in `raw/` stay until the new release is accepted.
- The 01A-98 workflow stages candidates separately and rolls back a failed promotion.

Processed releases, enforced by `gsa_versioning publish` inside `scripts/release_processed.sh`:

| Situation | Result |
|---|---|
| Same dataset version, same record files | `NO CHANGE`: nothing replaced |
| New dataset version | Current release and its manifest copied to `data/processed/gsa_releases/<old dataset_version>/`, every copy verified, then replaced |
| Same dataset version, different record files | `REFUSED`: either the source changed without a new dataset version or the pipeline changed; a pipeline fix needs `ALLOW_REPROCESS=1`, which archives the current release first as `<dataset_version>__run-<time>` |
| New output built from an archive whose SHA-256 is not in the raw manifest, or whose dataset version does not follow the manifest | `REFUSED` |
| An archive folder of that name already exists | `REFUSED`: archives are never overwritten |

One caution for the server owners: the pipeline writes its output to `data/processed/gsa_pvout_records.json`, which is also the server's default source. A candidate pipeline run in the server's working copy would therefore change the served data before validation. Run candidates in a separate working copy (stage 4), and set `GSA_RECORDS_PATH` to the verified release folder for the running server.

## 6. Tracing a value back to its source release

```
python -m src.preprocessing.gsa_versioning trace gsa:PVOUT:fairfax-va-gmu
```

Each line is checked, not only printed:

1. The record (value, unit, status) and its `dataset_version`.
2. The SHA-256 of the records file against the run manifest and the committed processed manifest.
3. The pipeline script and run time from the run manifest.
4. The verified source archive SHA-256 against the raw manifest entry.
5. The provider release: model version, provider file date and download URL.

It ends with `TRACE OK`, or `TRACE FAILED` if any link does not match.

## 7. Commands

| Command | Purpose |
|---|---|
| `python -m src.preprocessing.gsa_versioning check` | Has the provider published anything new? |
| `python -m src.preprocessing.gsa_versioning status` | Current release, archived releases, history |
| `python -m src.preprocessing.gsa_versioning trace <record_id>` | Source of one served value |
| `bash scripts/release_processed.sh` | Package a release safely (no change, archive or refuse) |
| `PROCESSED_DIR=<copy> python -m src.preprocessing.processed_manifest verify` | Verify a copied release |

## 8. Tests

`tests/unit/test_gsa_versioning.py` runs offline in continuous integration:

- **Criterion 1:** the raw manifest records version, date, size and checksum for every layer, and the pipeline's source identity matches it.
- **Criteria 2 and 3, source side:**
  - the real provider list saved on 4 October 2026 gives `NO CHANGE` for all nine layers, and the check writes nothing;
  - a size change and a date-only change are detected;
  - missing and new provider files are reported;
  - a pipeline that does not follow the manifest fails the check.
- **Criteria 3 and 5, processed side:**
  - publishing the same output twice replaces nothing;
  - a new dataset version archives the previous release first, byte for byte;
  - a same-version change is refused, or archived first when explicitly allowed;
  - an unvalidated source, a wrong dataset version or a tampered file is refused;
  - an existing archive is never overwritten.
- **Criterion 6:** a record traces to the provider release; a changed records file or a different source fails the trace; the history lists each release once.
- **Criterion 4:** this document names every stage and command.

## 9. Evidence on the real data

Run on 2026-10-04 in Colab from `main` at `091eec1` with the validated yearly PVOUT archive. Full commands and outputs: [`evidence/01A-93/real-data-evidence-2026-10-04.md`](evidence/01A-93/real-data-evidence-2026-10-04.md); the update-check result: [`evidence/01A-93/update-check-2026-10-04.json`](evidence/01A-93/update-check-2026-10-04.json).

| Step | Result |
|---|---|
| Live update check against the provider's download list | no change: all nine validated archives offered with the same size and file date |
| First release in a fresh checkout | packaged and verified (ALL PASS); record files identical to the 01A-78 validated artefacts: yes |
| Pipeline run again on the same archive, release packaged again | NO CHANGE; release folder byte-for-byte unchanged |
| Changed records under the same dataset version | REFUSED; release folder byte-for-byte unchanged |
| Simulated newer provider release (separate folder) | previous release archived to `gsa_releases/gsa-v2.2.68-2026-05-06/`, every file verified, before replacement |
| Trace of Fairfax, Reykjavik and the Virginia mean | TRACE OK for all three, back to `World_PVOUT_GISdata_LTAy_AvgDailyTotals_GlobalSolarAtlas-v2_GEOTIFF.zip` (file date 2026-05-06) |
| Release history | `docs/provenance/gsa_release_history.json` lists `gsa-v2.2.68-2026-05-06`, packaged from commit `56b2a61` |

## 10. Exit criteria

| Exit criterion | Where it is met |
|---|---|
| Current GSA source version/date is recorded in machine-readable or structured provenance | Section 1: `gsa_manifest.json`, `dataset_version`, run manifest, `gsa_release_history.json` |
| Repeatable update-check procedure determines whether the provider source has changed since the currently validated version | Section 2: `gsa_versioning check`; tests; live run in Section 9 |
| No-change condition is tested and does not unnecessarily replace the validated dataset | Section 3; tests; Section 9 |
| New-version workflow is documented as acquire, checksum, structural validation, preprocessing, quality validation, versioned processed artefact, downstream availability | Section 4 |
| Existing validated raw and processed versions are not silently overwritten when a source change is detected | Section 5; tests; Section 9 |
| Source version/provenance can be traced from a processed artefact back to the source release | Section 6: `gsa_versioning trace`; tests; Section 9 |
| Update procedure and test evidence are committed via PR and independently reviewed | Pull request for 01A-93 with this document, the code, the tests and the evidence; reviewer named on the card |

## 11. Limits and open items

- No scheduler is deployed. The check is run by hand, for example at the start of each sprint.
- The pipeline's source identity is written in its code. A new release needs those constants changed in the same pull request as the raw manifest. `gsa_versioning check` fails until they match, so a mismatch cannot pass unnoticed.
- Downloading and validating candidates automatically is the subject of 01A-98. This document uses the existing `acquire_gsa` commands for those stages until that work is merged.
- The server's default data path is the pipeline output (Section 5); pointing it at the verified release is a recommendation to the 01A-81 and 01A-82 owners.
