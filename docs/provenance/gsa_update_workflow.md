# GSA Dataset Update Workflow

## 1. Purpose

This document describes the reproducible update workflow developed for Task 01A-98 to detect and validate changes to the Global Solar Atlas (GSA) dataset.

The workflow was designed to identify changes in GSA source artifacts, avoid unnecessary reprocessing when source files are unchanged, validate changed artifacts before publication, and protect the last validated GSA dataset when validation fails.

The primary implementation is located in:

`src/preprocessing/gsa_update_workflow.py`

The associated unit tests are located in:

`tests/unit/test_gsa_update_workflow.py`

The existing GSA acquisition implementation is located in:

`src/preprocessing/acquire_gsa.py`

---

## 2. Current Source and Storage

Team Aurora uses Global Solar Atlas 2.0 data provided by Solargis for the World Bank Group / ESMAP.

The current validated source information is recorded in:

`docs/provenance/gsa_manifest.json`

The manifest records provider information and metadata for the selected GSA source archives, including:

- source filename
- source URL
- file size
- SHA-256 checksum
- provider file date
- retrieval timestamp (UTC, when an artifact is downloaded)
- retriever
- checksum source
- source metadata reference

The large raw GSA source artifacts are fully available on the project VM at `/srv/team-aurora/data/global-solar-atlas` and are intentionally not tracked in GitHub.

GitHub is used for project code, provenance manifests, documentation, tests, and architecture artifacts.

The shared GSA source data is available on the project VM to support downstream data access and MCP integration.

The update-validation logic is kept independent of the final storage location so that the same workflow can continue to be used after the storage migration.

---

## 3. Update Detection

The workflow uses the Global Solar Atlas provider download manifest configured in `acquire_gsa.py` to obtain metadata describing the currently available source files.

For each configured GSA layer, provider metadata is compared with metadata stored for the currently validated source artifact.

The lightweight change-detection step compares:

- filename
- provider file date
- file size

This allows the workflow to identify potential source changes without downloading and reprocessing the complete GSA dataset.

If no change is detected, the workflow stops and the current validated dataset remains in use.

If a change is detected, the affected artifact is treated as a candidate update and proceeds to retrieval and validation.

---

## 4. SHA-256 Checksum Verification

SHA-256 checksums for the currently validated GSA source artifacts are stored in:

`docs/provenance/gsa_manifest.json`

The update workflow includes functions to calculate the SHA-256 checksum of a newly retrieved candidate artifact and compare it with the checksum stored for the currently validated artifact.

A matching SHA-256 checksum indicates that the retrieved file content is unchanged. When provider metadata changes but the downloaded SHA-256 remains identical, the observed provider file date, size, and checksum are returned to main() and saved under acknowledged_provider_metadata in the runtime state file. Subsequent checks compare provider metadata with either the validated manifest or the acknowledged entry, avoiding another download for the same observation. This path skips validation and preprocessing and does not modify gsa_manifest.json. Only successful validated publication may update the validated-release manifest.


A different SHA-256 checksum identifies changed source content and requires the candidate to proceed through the defined validation and preprocessing workflow.

Provider metadata is therefore used for lightweight change detection, while SHA-256 provides content-level verification after retrieval.

---

## 5. Candidate Retrieval and Isolation

Changed artifacts are retrieved as candidate files rather than immediately replacing the currently validated GSA dataset.

The workflow can assemble a complete candidate release by combining newly retrieved changed artifacts with unchanged artifacts from the current validated release.

The candidate release is staged separately from the validated dataset. ZIP members are checked before extraction, and absolute paths or parent-directory (`..`) traversal paths are rejected so that archive contents cannot escape the staging directory.

This isolation prevents newly retrieved data from replacing the current validated source before validation succeeds.

---

## 6. Candidate Validation

Candidate validation includes the following checks where applicable:

1. Confirm that the candidate archive exists.
2. Confirm that it is a valid ZIP archive.
3. Confirm that expected GeoTIFF content is present.
4. Perform a ZIP integrity check.
5. Verify the expected raster inventory.
6. Confirm that GeoTIFF files can be opened.
7. Check raster dimensions, bands, coordinate reference information, and readable data.
8. Generate candidate provenance metadata.
9. Record file size and SHA-256 checksum.
10. Run the existing GSA quality-audit workflow.

The existing quality-audit implementation is located in:

`src/preprocessing/audit_gsa_quality.py`

The quality-audit gate compares candidate pilot coverage with the documented baseline. Known baseline exceptions, such as the documented Reykjavik partial-coverage case, are accepted only when the candidate does not introduce additional missing layers. New or worsened coverage gaps cause validation to fail.

The candidate must include every place recorded in the baseline pilot coverage. If any baseline place is absent from pilot-coverage.csv, the audit fails even when all remaining candidate rows report covered.
A candidate must pass the required validation checks before it can be promoted.

---

## 7. Update and Publication Workflow

The implemented update workflow follows this sequence:

```text
GSA provider
     |
     v
Retrieve provider metadata
     |
     v
Compare with validated manifest
     |
     +---- unchanged ----> Stop
     |                     Keep current validated dataset
     |
     v
Changed source detected
     |
     v
Retrieve candidate artifact(s)
     |
     v
Generate SHA-256 and candidate provenance
     |
     v
Assemble and stage candidate release separately
     |
     v
Validate archive and raster structure
     |
     v
Run GSA quality audit / preprocessing validation
     |
     +---- validation fails ----> Reject candidate
     |                            Keep current validated dataset
     |
     v
Validation passes
     |
     v
Promote validated candidate
     |
     v
Update manifest and provenance information
```

Only a successfully validated candidate is eligible for promotion.

The raw GSA data is available on the project VM at `/srv/team-aurora/data/global-solar-atlas`. Runtime execution uses the same raw-data configuration as the acquisition workflow and honors the `GSA_RAW_DIR` environment variable. The update-validation logic therefore remains portable rather than being hardcoded to a repository-local raw-data path.

### 7.1 Hand-off to Task 01A-93

Task 01A-98 detects, retrieves, validates, and promotes raw GSA candidate releases. After successful raw promotion, the downstream processed release follows Task 01A-93 through `gsa_versioning publish` and `gsa_versioning record`, as documented in `docs/provenance/gsa_update_and_versioning.md`.

Both workflows read `docs/provenance/gsa_manifest.json`. Raw promotion and processed-release publication therefore form one end-to-end release path. A successful raw promotion does not by itself mean that the processed release has been published or recorded.



---

## 8. Failure Protection

The workflow was designed so that failed validation does not replace the last validated GSA dataset.

Candidate files remain isolated during retrieval, staging, and validation. Retrieval failures are recorded with the `download_failed` workflow action and leave the current validated release in place.

Failures after download, including a missing downloaded candidate, candidate-release assembly, manifest preparation, or staging, are recorded as candidate_failed. The run status records validation_status as not_run and publication_status as current_retained. The workflow returns the failure so main() saves last_checked and exits with a non-zero status.

Promotion requires successful validation. Release-level promotion also includes rollback behavior for publication failures so that the previously validated release can be preserved if replacement cannot be completed successfully.

Unit tests cover:

- failed validation
- successful promotion
- publication failure
- rollback behavior

---

## 9. Version and Provenance Recording

For the validated source and candidate releases, the workflow records or preserves available information including:

- provider/model information
- source filename
- source URL
- provider file date
- retrieval timestamp (UTC, when an artifact is downloaded)
- retriever
- file size
- SHA-256 checksum
- candidate manifest information
- validation/audit evidence
- workflow outcome

The GSA provenance manifest remains the GitHub record describing the validated source artifacts used by the project.

---

## 10. Update Monitoring

The implementation also supports periodic source-update checks.

Runtime monitoring state and workflow status records are stored under:

`data/interim/gsa_update/`

This runtime location is intentionally excluded from Git so routine checks do not modify tracked provenance files. The monitoring state records:

- monitoring year
- last checked date
- whether monitoring for the year is complete
- last monitoring action
- acknowledged provider metadata for checksum-identical artifacts

Each workflow execution also writes a run-level status record at:

`data/interim/gsa_update/status/run.json`

The run-level record captures the source version where available, check timestamp, retrieval timestamp when an artifact was downloaded, workflow action, validation status, and publication status. Candidate-layer status records additionally preserve the previous and candidate SHA-256 checksums.

In addition to the latest status files, the workflow writes timestamped append-only history snapshots under `data/interim/gsa_update/status/history/`. Run-level and per-layer snapshots preserve previous workflow outcomes for audit and provenance traceability without changing the monitoring state file.

The monitoring logic supports a 15-day interval and automatically begins a new monitoring cycle when the calendar year changes. This interval is implemented as workflow logic only; no automated 15-day scheduler is currently deployed.

A safe detection-only check can be executed with:

`python -m src.preprocessing.gsa_update_workflow`

Detection-only mode does not download, validate, preprocess, or publish candidate artifacts.

To explicitly run the complete candidate workflow when an update is due, use:

`python -m src.preprocessing.gsa_update_workflow --apply`

The `--apply` path performs candidate retrieval, SHA-256 comparison, validation, preprocessing/audit, and validation-gated publication. If provider metadata changes but the downloaded SHA-256 is identical to the stored checksum, the complete validation/preprocessing workflow is skipped.

During development, a real provider check was performed. No new GSA source update was detected, and the monitoring state recorded the check date and unchanged result.

Scheduled execution infrastructure is separate from the core Task 01A-98 update-validation workflow and has not been deployed as part of this task.

---

## 11. Testing

The update workflow is tested in:

`tests/unit/test_gsa_update_workflow.py`

The tests cover:

- SHA-256 generation and comparison
- update-check timing
- calendar-year monitoring reset
- provider metadata lookup
- unchanged-source detection
- changed-source detection
- candidate ZIP validation
- raster validation
- candidate staging
- candidate manifest generation
- quality-audit invocation
- complete release inventory validation
- candidate download handling
- candidate-release assembly
- failed-validation protection
- successful promotion
- publication failure
- rollback behavior
- workflow decision paths
- detection-only and explicit `--apply` entry-point behavior
- per-run and per-layer status/provenance recording
- date-only changes acknowledged across two due checks without another download or manifest modification
- candidate assembly failure recorded as candidate_failed
- rejection of candidates missing a baseline pilot place

The dedicated Task 01A-98 test suite completed successfully with:

`83 passed`

A real provider update check also completed successfully and reported:

`No GSA source update detected.`

---

## 12. Exit Criteria Traceability

| Exit Criterion | Implementation / Evidence |
|---|---|
| GSA source retrieval/update mechanism is documented. | This document, `acquire_gsa.py`, and `gsa_update_workflow.py`. |
| SHA-256 checksum is generated and stored for the current GSA source artifact(s). | `gsa_manifest.json` and checksum implementation. |
| A method for comparing the stored SHA-256 with a newly retrieved artifact is implemented or demonstrated. | `sha256_of()` and `compare_checksum()` with unit tests. |
| Unchanged files are identified without unnecessarily rerunning the complete processing workflow. | Provider metadata comparison plus post-download SHA-256 comparison; checksum-identical candidates skip validation and preprocessing. |
| Changed files trigger the defined validation and preprocessing workflow. | Explicit `--apply` execution invokes candidate retrieval, checksum comparison, staging, validation, quality audit/preprocessing, and validation-gated publication. |
| Source version/release information, retrieval timestamp, checksum, and validation status are recorded where available. | Run-level status records capture each workflow execution; candidate-layer status records preserve previous/candidate SHA-256 values, retrieval timestamp, validation status, and publication status. |
| Failed validation does not replace the last validated GSA dataset. | Validation-gated promotion, publication-failure handling, and rollback tests. |
| GSA update workflow is documented and independently reviewed. | This document satisfies the documentation requirement. Independent review will be recorded through pull-request review by another Team Aurora member. |


---

## 13. Independent Review

| Reviewer | Date | Outcome |
|---|---|---|
| Matt | Pending final review | Changes requested; fixes prepared for re-review. Approval pending. |

The reviewer, review date, and final outcome will be updated after independent approval.
