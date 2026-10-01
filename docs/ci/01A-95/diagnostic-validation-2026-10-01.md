# CI diagnostic validation — October 1, 2026

The real GSA server returned Fairfax PVOUT `4.010000228881836`; a deliberately wrong `-999` assertion failed through real MCP stdio in an offline Aurora container. The proposed GitHub status formatter produces:

```text
[isolated-v2] FAIL test_gsa_intentional_wrong_value: AssertionError: assert 4.010000228881836 == -999
```

The [sanitized result JSON](diagnostic-result-2026-10-01.json) contains the actual traceback, image/archive/controller hashes, regression summaries, and status API payload. Teammates can read this failure without VM access.

## Execution and scope

- Host: Aurora, October 1, 2026. Immutable image: `sha256:d83e80a3820d96f537877d7f4dc902fe2cbcbae8c78bfee32bc3616675f2a092`.
- The controlled source archive contains unchanged `src/mcp` and `src/schema` modules from PR #42 head `f29a6ef`, the hash-pinned records snapshot, pilot places CSV, GSA manifest, and `requirements-mcp.txt`. An otherwise passing unit fixture and the deliberate MCP assertion below are added; application requirements are empty because this narrow fixture needs only the MCP lock.
- Executed through the trusted offline image using the candidate controller's `--archive` mode. One real MCP test failed for the intentional value mismatch; this is not a mock result, a production dataset failure, or a broken test committed to the project suite.
- All 25 VM controller/container/credential regressions passed, zero skips, in 184.414 seconds. After improving extraction from pytest's truncated summary and nested exception-group traceback, 12 controller/credential regressions passed again; 13 container tests were not repeated for that formatting-only change. Separate hashes in the JSON distinguish these versions. The final formatter was also applied to the retained actual failure excerpt.
- Local PR application/MCP suite: 377 passed, zero skips. Black and diff checks passed.
- Initial fixture assembly attempts were not acceptance evidence: one omitted `src.schema`, and another ended during job setup. The final run above includes the schema and reaches the intended numerical assertion.

The test body used for the controlled run was:

```python
import asyncio
import sys
from mcp import Client
from mcp.client.stdio import StdioServerParameters


def test_gsa_intentional_wrong_value():
    async def check():
        params = StdioServerParameters(
            command=sys.executable, args=["-m", "src.mcp.server"]
        )
        async with Client(params, read_timeout_seconds=10) as client:
            result = await client.call_tool(
                "get_gsa_pilot_pvout", {"place": "Fairfax, VA (GMU)"}
            )
            assert result.structured_content["value"] == -999

    asyncio.run(check())
```

## Operational boundary and remaining acceptance

The candidate controller was staged separately under `/home/jkope/ci-feedback-20261001`; it was **not installed** over `/opt/team-aurora-ci`. No real credential was used by the validation or passed to its jobs. The status API payload was captured locally and was **not posted as a false production failure** on a healthy PR. This record proves the real failing run and proposed status content; installed-controller publication remains a post-review acceptance step.

The timer was temporarily paused for isolated container validation and restored afterward. Wait for the service ActiveState to become `inactive` or `failed`, including time in `activating`/`deactivating`, before launching validation; the service's container cleanup must not overlap a validation job. The installed release remains `20260929T173302Z`.

After reviewer approval, deploy an atomic reviewed release following `scripts/ci/VM-MIGRATION.md`, verify status publication from the installed controller, then request EC4/EC6 sign-off. Do not claim deployment or reviewer approval from this offline evidence.
