# 01A-224 — Re-freeze of the evaluation version before Campaign 1

YouTrack: https://daencapstone.myjetbrains.com/youtrack/issue/01A-224 (part of story 01A-167)

Status: **Re-frozen on 11 November 2026.** Campaign 1 runs from a worktree at main commit
`bc10701d0eb7cc7ff4a7ca93a542e3fb91cc4e39` (the merge of pull request 136, 01A-179). The smoke test ran on exactly this
commit with a clean tree. This record replaces the configuration in
[`docs/evaluation/01A-170/README.md`](../01A-170/README.md) (31 October) for Campaign 1; everything not listed here is
unchanged from that file.

## Why

The first freeze (31 October, commit `7d2da23`) was the version measured in the before sample. Since then the system was
optimised (an index for the NASA POWER store, compact tool results, runner limits, a token counter) and the grader and the
question bank were corrected (01A-179). Campaign 1 must run on the optimised version, so that the "before" and "after"
measurements compare the same questions on two known versions. The full list of changes with their dates and reasons is the
table "Changes after the freeze" in the 01A-170 file.

## Frozen configuration for Campaign 1

| Item | Value |
|---|---|
| Campaign commit | `bc10701d0eb7cc7ff4a7ca93a542e3fb91cc4e39` (main after pull request 136). Run the campaign from a worktree at this commit. A later merge that only adds documentation does not change the code |
| Clean tree | yes (`tracked_files_clean: true` in the smoke-test evidence, run on the Aurora VM at this commit) |
| NASA POWER store version | `nasa-power-daily-20261027-r20261030T061501236256Z` (published 2026-10-30 06:16 UTC; 1,713,972 rows; SHA-256 `f572b88ec9868d9755f427f9ff18488f9321d3c7af3e133e87f8bdaa105ad13d`). The same store as in the 31 October freeze. The server finds it through `NASA_POWER_STORE=/srv/team-aurora/data/nasa_power_sprint3`, which **must be set** in the shell that starts the runner (without it the three NASA POWER tools return `data_access_failure`) |
| GSA release | gsa-v2.2.68-2026-05-06 (hash-pinned snapshot `tests/fixtures/mcp/gsa_pvout_records_snapshot.json`), unchanged |
| Model and endpoint | `climategpt4-moe36-int4`, models.climategpt.app, `/v1/chat/completions` (unchanged) |
| System prompts | SHA-256 MCP mode `9dfafc38daa3a9365daf550d9763fa079d7cbcd9cf9f44f6a3a6593c40948081`, baseline mode `4ac5b3ada2fbc274c3ae09e8cf9ce318d0d0239d538f4e8feca70b43db68d67e` (unchanged) |
| Tools offered | 7 (all MCP tools). Result format: the compact formats of the 01A-216 versions |
| Runner grader | `01A-216.2` (01A-179); answer checklist version `01A-154.2` |
| Question bank | `docs/testing/01A-151-question-generation/question_bank.csv`, SHA-256 `c0df51151c5b8b50a3f87e1eadb8c8ae4e82cc49cad0a3022774b36ad1e98b59`, 277 questions (check with `sha256sum` before the first request). The frozen bank of 31 October had SHA-256 `0bf19f1f8a1b0a172d0fd8040b71586bb1d055828eea8305e60baef818f01e53` |
| Modes | baseline (no tools) and MCP |
| Repeats | 3 per question and mode |
| Request order | sequential, one at a time |
| Key | Team A key, loaded from `/etc/team-aurora/.env`; never printed or stored in any output |

### Question bank and grader changes since 31 October (01A-179)

The bank changed in four rows, and the grader and answer checklist changed. The question count (277) and the question ids
did not change.

| Item | Change |
|---|---|
| B016, B017 | Re-keyed from "unsupported" to "available, qualified": answered with the NASA POWER seasonal tool, labelled as irradiance, not GSA PVOUT |
| B024 | Obsolete checklist item removed (`SEASONAL_NOT_SERVED`); the expected-answer text allows seasonal irradiance as labelled evidence |
| B025 | The question now names Fairfax, Virginia |
| B041, B052 | The automatic check no longer requires an unasked value or unit; B041 accepts the sources-list tool |
| Runner grader | `01A-216.1` to `01A-216.2`: more decline wordings, displayed rounding for percentages, no "decline and value" flag when the decline concerns a policy decision, map or ranking |

Regrade of the frozen before-sample MCP runs with the new grader: 91 of 102 answers pass (83 of 102 before). Details and
the per-question table: [`docs/evaluation/01A-179/`](../01A-179/README.md).

## Recorded hashes and run settings

| Item | Value |
|---|---|
| Tool schemas as sent | SHA-256 `029072d476adaf43bd4c2e4d42c88a230fa9f1264fb7af1de6b5cd6cd6f4d74b` (7 tools). Method: the `run.tools_sent` list of a `--steps-out` file, serialised with `json.dumps(tools, sort_keys=True, separators=(",", ":"), ensure_ascii=False)`. Check with the command below after any Campaign 1 batch |
| System prompts | unchanged from the 31 October freeze (hashes in the table above) |
| Tokenizer and chat template | `tokenizer.json` SHA-256 `5f9e4d4901a92b997e463c1f46055088b6cca5ca61a6522d1b9f64c4bb81cb42`, `tokenizer_config.json` SHA-256 `5186f0defcd7f232382c7f0aebcd2252d073bb921ab240e407b7ae8745d2b29b` (Qwen3.6-35B-A3B, pinned by the 01A-220 gate). **Campaign 1 does not supply them**, so the token gate records `mode: disabled`; they are used offline for the token profile (01A-225) and by Campaign 2 |
| Pause between requests | none (`--no-pause`) |
| Timeout and retries | 90 s per request; one retry after a 120 s cooldown, a second timeout stops the campaign; `--continue-on-client-error` |
| Request limit | per batch, `--max-requests`: baseline ceil(3N × 1.2) (501 and 497); MCP 3N × 4 (828 and 840: three repeats, up to 4 model requests per question), as in the 31 October freeze (caps in the commands below) |
| Round limit | `MAX_ROUNDS = 4` model requests per user turn (as in the first freeze) |
| Turn, fan-out and duplicate-call limits | off (`--max-user-turns`, `--max-tool-calls-per-response`, `--max-duplicate-calls`, `--max-network-retries` are not passed); used from Campaign 2 only |
| Token-gate mode | disabled (see above); default policy values if enabled: limit 8,000, output allowance 2,048, margin 128 |
| Repeats | 3 per question and mode |

```bash
python3 -c "import json,hashlib,sys;t=json.load(open(sys.argv[1]))['run']['tools_sent'];print(hashlib.sha256(json.dumps(t,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest())" RUN-mcp-B001-B069-steps.json
```

### Changes since the 31 October freeze, with their cards

The full list, with dates and reasons, is the table "Changes after the freeze" in the 01A-170 file. In short, Campaign 1 includes
the NASA POWER index and the `--no-pause` option (01A-219), the compact tool results `01A-216-v1.1r2`, `v1.2r1` and
`v1.3r1` (01A-216), the opt-in runner limits (01A-217, off in Campaign 1), the token counter (01A-220, disabled in Campaign 1),
the optional HTTP transport (01A-214, not used by the runner), and the corrected grader and question bank (01A-179).
The tool descriptions and the system prompt are not changed since the freeze; the description edits of 01A-178 dated
28 October were already part of the first freeze. Not in Campaign 1: the conversation memory (01A-221) and the open 01A-178
branches; both are not merged.

## Smoke test

Run on the Aurora VM on 11 November 2026 at the campaign commit, one request at a time, one repeat, with the six smoke
questions of the 31 October smoke test and the pilot question P-B082 for the seventh tool.

| Check | Result |
|---|---|
| Six smoke questions (B001, B004, B007, B038, B059, B065) | 6 of 6 answers pass, 6 of 6 tool checks pass, 0 endpoint errors, 12 requests |
| Seven tools called | six tools in the six smoke questions; the list-sources tool in P-B082 (second try), returned with no error |
| P-B082 answer | graded fail, as on 31 October: the model kept requesting daily NASA POWER values for every day of 2020 until the round limit (4 requests) instead of declining. A model result, not a tool fault |
| Data store | version and SHA-256 as above (read from `current.json` on the VM) |

Prompt tokens as counted by the server (first request, then the request after the tool result), for the six smoke questions:

| Question | First request | Second request |
|---|---|---|
| B001 | 5,060 | 5,610 |
| B004 | 5,056 | 5,986 |
| B007 | 5,059 | 5,632 |
| B038 | 5,064 | 5,734 |
| B059 | 5,071 | 6,732 |
| B065 | 5,074 | 7,067 |

The first request is a median 5,062 tokens (the before sample: 5,067), almost all of it the seven tool schemas (4,792 tokens
in the before-sample profile). The tool schemas are unchanged since the first freeze: the SHA-256 of the tools as sent is the same on 31 October and on 11 November (`029072d4…f4d74b`), so the schema size after the changes equals the size before. Two counts are in use: 4,792 tokens is the schema as the chat template renders it (the 01A-215 profile and the 01A-220 replay); the figure of 4,827 tokens on the card is the same schemas counted with the seven `additionalProperties` fields (+35 tokens), the earlier 01A-220 counting that was superseded. This is only a six-question check; the token size of every Campaign 1 request is measured in
the Campaign 1 token profile (01A-225).

Settings of the smoke test: it ran with the runner defaults of the 31 October smoke test (`pause_seconds: 2.0`, no `--no-pause`, `--continue-on-client-error` off), not with the frozen Campaign 1 flags (`--no-pause`, `--continue-on-client-error`). It checks the code, the data and the seven tools at the campaign commit; it is not a test of the Campaign 1 command line.

Evidence: [`smoke-test-2026-11-11/`](smoke-test-2026-11-11/) holds the result and step files of the six-question run and
the P-B082 run.

Attempts that are **not** evidence, kept here for the record:

1. First run: the question set was not restricted with `--only`, so the runner used its default set of 26 questions and
   stopped at the 60-request cap (`aborted=True`). A command mistake, not a system fault.
2. Second run, six questions: the three NASA POWER questions failed with `data_access_failure` because `NASA_POWER_STORE`
   was not set in the new worktree. The GSA tools passed. After setting it, the third run passed 6 of 6.
3. First P-B082 run: the model answered without calling a tool (`requests=1`), so it did not exercise the seventh tool. The
   second run called it.

## Known Campaign 1 risk: question B024

B024 ends without a final answer in about 4 of 10 runs in both the control and the compact version (it hits the tool-round limit,
`max_tool_rounds_exceeded`): 10-versus-10 rerun, `docs/evaluation/01A-216/b024-10v10/` (pull request 132). The compact commit
tested there was `049d478` (main at the time of the rerun). The changes that could alter this behaviour (the tool-metadata
iterations of 01A-178 and the conversation memory of 01A-221) are not merged, so no new rerun is needed at `bc10701`. B024 is
carried into Campaign 1 as a known risk and reported as such.

## Campaign 1 commands

From the repository root, in a worktree at the campaign commit, in a shell where the key is loaded from the environment
(never on the command line) and `NASA_POWER_STORE` is set:

```bash
set +x; set -a; source /etc/team-aurora/.env; set +a
export NASA_POWER_STORE=/srv/team-aurora/data/nasa_power_sprint3
sha256sum docs/testing/01A-151-question-generation/question_bank.csv   # must start with c0df5115
```

`--only` takes the ids of one batch. The batches and the request caps (baseline `ceil(3N × 1.2)`, MCP `3N × 4`) are those of
the 31 October freeze, because the bank still has 277 questions with the same ids:

```bash
# Baseline, batch B001-B139 (N = 139, cap 501); repeat for B140-B277 (N = 138, cap 497)
python3 -m scripts.integration.climategpt_mcp_nl --mode baseline \
  --bank docs/testing/01A-151-question-generation/question_bank.csv \
  --only $(printf 'B%03d ' $(seq 1 139)) \
  --repeats 3 --no-pause --timeout 90 --max-requests 501 \
  --continue-on-client-error --out RUN-baseline-B001-B139.json \
  --steps-out RUN-baseline-B001-B139-steps.json

# MCP, batch B001-B069 (N = 69, cap 828); repeat for B070-B139 (N = 70, cap 840), B140-B208 (N = 69, cap 828), B209-B277 (N = 69, cap 828)
python3 -m scripts.integration.climategpt_mcp_nl --mode mcp \
  --bank docs/testing/01A-151-question-generation/question_bank.csv \
  --only $(printf 'B%03d ' $(seq 1 69)) \
  --repeats 3 --no-pause --timeout 90 --max-requests 828 \
  --continue-on-client-error --out RUN-mcp-B001-B069.json \
  --steps-out RUN-mcp-B001-B069-steps.json
```

Differences from the 31 October commands: `--no-pause` instead of `--pause 2` (the routine pause was removed from the
plan; confirmed by Matthew on 11 November 2026: both 01A-219 pilot reruns ran without the pause, one request at a time, with
0 errors, and it cut about 4 s from each MCP run), and `--steps-out` in both modes, so that the
token profile of Campaign 1 can be made from the step files. Output files are never overwritten. If a run stops, resume with
`--only` for the questions not yet completed, into a new output file. Campaign 1 runs without the token files, so the token
gate records `mode: disabled` and the command line stays that of the first freeze.

Campaign 2 uses a later commit with the variants of 01A-178; its frozen commit and batch plan are filled into
`scripts/evaluation/run_campaign_2.sh` when Campaign 2 starts. Only the bank checksum in that script was updated here.

## Entry conditions

- [x] Grader and question-bank corrections (01A-179) merged
- [x] Optimisations merged (01A-216, 01A-217, 01A-219, 01A-220)
- [x] Smoke test passed with zero endpoint errors; all seven tools called
- [x] Main commit recorded and the tree is clean
- [x] Store version pinned and recorded (unchanged)
- [x] New bank checksum recorded
- [ ] Campaign 1 started (01A-171)

## Changes after this freeze

Any change to code, data, questions or settings after this re-freeze is listed in the table "Changes after the freeze" in
[`docs/evaluation/01A-170/README.md`](../01A-170/README.md), with its date, reason and the card that approved it.
