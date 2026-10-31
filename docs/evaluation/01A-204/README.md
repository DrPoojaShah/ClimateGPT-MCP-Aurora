# 01A-204 Remaining Detailed Test Execution

## Result

All 15 remaining 01A-134 detailed test cases were executed and human-reviewed.

- Executed: 15
- Verified: 4
- Failing executions: 11
- Real model/system failures handed to 01A-177: 7
- Question/test-case problems handed to 01A-179: 4

The four question problems are B018, B023, B025, and B031. In each case,
clarification was appropriate because required context was absent and there
was no prior conversation.

B034 is a human-reviewed pass. The automated grader's decline-phrase rule
reported a false negative even though the model correctly requested the missing
location and invented no value.

B026 initially timed out at the model endpoint. A required retry completed
successfully with zero MCP errors. The retry still failed human review because
the answer overclaimed the relationship and provenance between GSA PVOUT and
NASA POWER irradiance. The original timeout is therefore not used as the final
B026 failure cause.

## Run metadata

- Run date: `2026-10-31`
- Main/base SHA: `3e385c149a574b43e6cd1c3ae29b3f82a13175b8`
- NASA POWER dataset version: `nasa-power-daily-20261027-r20261030T061501236256Z`
- NASA POWER run ID: `r20261030T061501236256Z`
- NASA POWER data SHA-256: `f572b88ec9868d9755f427f9ff18488f9321d3c7af3e133e87f8bdaa105ad13d`
- NASA POWER store: `/srv/team-aurora/data/nasa_power_sprint3`
- Docker data-access requirement: supplementary group `aurora-data` / GID 1008

The initial Docker execution did not inherit GID 1008 and therefore produced
NASA POWER `data_access_failure` responses. Those environment-contaminated
results were not used as final evidence.

## Evidence

- `execution_results.csv`
- `01A-177-failure-handoff.csv`
- `01A-179-question-handoff.csv`
- `pending-14-evidence-part1.json`
- `pending-14-steps-part1.json`
- `pending-14-evidence-part2.json`
- `pending-14-steps-part2.json`
- `B026-retry-evidence.json`
- `B026-retry-steps.json`
- `TC-134-162-evidence.txt`

## 01A-155 failure categories

The handoff uses the 01A-155 taxonomy:

- `model`
- `grader`
- `MCP design`
- `data`
- `question`
- `capability gap`

The seven 01A-177 rows are classified as `model`.
The four 01A-179 rows are classified as `question`.
B034 exposed a `grader` false negative but remains verified.

## TC-134-162

TC-134-162 verifies that a two-year NASA POWER period is not returned as a
valid period mean when the minimum-period requirement is three years.

Command used:

```bash
sudo docker run --rm \
  --user "$(id -u):$(id -g)" \
  --group-add 1008 \
  --entrypoint /bin/sh \
  -e HOME=/tmp \
  -v "$PWD:/work/src" \
  -v /srv/team-aurora:/srv/team-aurora:ro \
  -w /work/src \
  aurora-ci-01a204 \
  -c '
set -eu

python -m venv /tmp/aurora-run

/tmp/aurora-run/bin/python -m pip install \
  --no-index --no-cache-dir --only-binary=:all: \
  --find-links=/opt/wheels \
  -r requirements.txt >/dev/null

/tmp/aurora-run/bin/python - <<PY
import json
from pathlib import Path
from scripts.evaluation import compute_expected_answers as cea

store = cea.Store(Path("/srv/team-aurora/data/nasa_power_sprint3"))

spec = {
    "kind": "nasa_period_mean",
    "place": "Fairfax, VA (GMU)",
    "parameter": "T2M",
    "years": [2006, 2007],
}

result = cea.answer(spec, cea.Data(None, store))
print(json.dumps(result, indent=2))

assert result["status"] == "insufficient_data"
assert result["reason"] == "too_few_periods"

print("PASS: TC-134-162 behavior verified.")
PY
'
```

Observed result:

- `status = insufficient_data`
- `reason = too_few_periods`
- `n_expected = 2`
- `n_valid = 2`
- `mean = null`

## Validation

- `scripts/validation/validate_01A_134_test_cases.py`
- `scripts/validation/validate_01A_204_execution_results.py`
- The original 162-case 01A-134 design-time catalogue remains unchanged.
