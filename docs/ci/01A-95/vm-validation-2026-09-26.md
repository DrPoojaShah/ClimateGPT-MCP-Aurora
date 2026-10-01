# GMU VM validation — September 26, 2026 EDT

All requested preparation suites passed through the deployed isolated CI image.
The validation ran September 27 00:24–00:29 UTC (September 26 Eastern).
Machine-readable SHA/time evidence: [JSON](vm-validation-2026-09-26.json).

- Host: `aurora`; installed release `20260925T170545Z`.
- Immutable image: `sha256:7b457667088b0ec4f47955c7409cc3e2693a7187677a1a5c293b2044c0401a40`.
- Reviewed main `2e67d5f` controller/job matched the installed release byte-for-byte; installed hashes matched its manifest.
- Full trusted CI regression suite: **20 passed, 0 skipped**, 225.259 seconds. Included actual reference-MCP pass and intentional assertion failure, missing/invalid dependency locks, container restrictions, cleanup, offline dependencies and credential preflight. Intentional failures were confined to synthetic regression archives and asserted as expected outcomes; no broken test was pushed and no failure status was posted against a shared PR.

| Exact source archive | Result | Test evidence |
|---|---|---|
| PR20 `37302c5447b9b23cd44d39053da8911d6595d324` | Passed | 23 unit passed / 1 skipped; 6 MCP passed / 1 expected legacy-ping warning |
| PR21 `b7d7515f2d4606ef6982925cd080f67fc569cb0a` | Passed | 89 unit passed / 1 skipped |
| PR27 `6f463fff6d8c3366cd07792cff7d7d710344165e` | Passed | 99 unit passed / 1 skipped / 18 rasterio warnings |
| PR32 initial preparation `7ccebd4e0cc41098fac26a6ca9ab7f544d846147` | Passed | 23 unit passed / 1 skipped |

Each archive also passed fatal-error flake8 and Black under the trusted image.
The single skip in each application suite is the existing optional pyarrow
Parquet serialization test; pyarrow is not in that environment. This is distinct
from the passing DuckDB Parquet regression. The Parquet coverage follow-up tracks the gap; it
must not be described as full Parquet serialization coverage.

The timer was stopped before validation, no active service was interrupted, and
an exit trap restored it after validation. Final timer state: active. No controller,
image or credentials were changed. Raw logs remain local; only concise sanitized
evidence is committed. The subsequent evidence-only commit does not change test
code. PR archives were tested separately, not as an unreviewed merged combination.

## What remains for 01A-95

The real GSA server/data-access acceptance is still pending 01A-81 and validated
pipeline output. These runs establish that the current foundation can execute
reference protocol checks, response assertions and comparators in CI. They do not
prove a real GSA tool call. Repeat success/failure acceptance with the delivered
server, explicit offline dependencies/configuration and independent expectations;
obtain a non-author review before task completion.
