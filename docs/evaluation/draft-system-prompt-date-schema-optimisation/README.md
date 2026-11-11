Draft card (not yet on YouTrack): Optimise the System Prompt and Tool Schemas, and Give the Model Today's Date. Do not merge until Campaign 1 (01A-171) is complete.

# Prompt and schema variants: what was built and what was measured

Partner meeting, 10 November 2026: put today's date in the system prompt,
shorten the tool schemas, make tool results more compact, and compare prompt
and schema variants, reporting negative results too. This work extends the
01A-178 measured loop and uses its change log.

**Status.** Everything that needs no model request is built, tested and
measured. The live comparison of the variants has not been run: it sends
ClimateGPT requests, and it is blocked until Campaign 2 is complete and Matt
approves it (Matt, 11 November 2026).
No model request was sent for this work.

## No effect on results

Matt's decision (10 November 2026): this branch may be merged after Campaign 1,
and merging it must not change any result. Campaign 2 runs with everything
below off, which is the default.

**Off by default.** With no setting, the tool list, every tool result, the
system prompts, every request and the evidence settings are byte-identical to
`main` (`1bc98e7`, the commit this branch starts from).

| New behaviour | Default (off) | How to turn it on |
|---|---|---|
| Today's date in the system prompt | no date | runner `--system-prompt-date run` |
| Prompt wording that names both tool families | Campaign 1 wording | runner `--system-prompt-version v2-both-families` |
| Qualifications in the tool descriptions, not in each result | in each result | server `TEAM_AURORA_RESULT_QUALIFICATIONS=in-description` |
| Short tool descriptions and schemas | Campaign 1 descriptions and schemas | server `TEAM_AURORA_TOOL_DESCRIPTIONS=short-v1` |
| Compact results | Campaign 1 results | server `TEAM_AURORA_RESULT_FORMAT=compact-v1` |
| Extra evidence keys (variant settings, run date, hash of the tools sent) | not written | written when a prompt option above is used, when one of the three server variables is set to any non-empty value (also its default, such as `frozen`), with `--expect-run-date`, or with `--record-variant-settings` |
| Stop if the run date is not the expected one | no check | runner `--expect-run-date YYYY-MM-DD` |

The three server settings are environment variables of the MCP server; the
runner forwards them only when they are set. Unset or empty means off, and an
unknown value is an error, not a silent default.

**Test.** `tests/mcp/test_default_path_matches_main.py` (11 tests) builds one
snapshot of the default path from this branch, with every setting unset, and
compares it two ways:

1. With `main` itself, on the same machine: the test extracts the files of
   `main` (`1bc98e7`) from git, runs `tests/mcp/default_path_snapshot.py` on
   them in a separate process, and requires the same bytes as this branch
   gives. It is skipped where that commit is not in the local repository.
2. With `tests/fixtures/mcp/default-path-main-1bc98e7.json`, the same snapshot
   written from `main` on the Mac. This runs everywhere. Numbers in tool
   results must agree to nine significant digits, because the means of the
   temporary NASA POWER store differ after the 12th digit between arm64 and
   x86-64, on `main` as on this branch; everything else, and on arm64 the
   numbers too, is compared exactly.

The snapshot script calls only what `main` also has. It holds:

- the real server's tool list (also serialised, so key order is compared);
- the result of seven successful calls and two errors;
- the system prompts and every request of seven offline runs: MCP and baseline
  mode, a tool round trip, two-turn conversations, an endpoint error that stops
  the run, and a run with the three server settings set to the empty string;
- for each run the exit status, the evidence settings (keys in file order) and
  records, the steps evidence, and the evidence graded again with `--regrade`.

Fields that differ on every run or machine are left out (times, latencies, the
commit, the host, paths); where they are is recorded, so a removed one is
noticed. A last test turns one setting on and checks that the snapshot differs.

**Limits of the test.** It samples the default path; it is not a proof for
every input. Not covered: the live endpoint and the stdio transport (no
request may be sent), timeouts and their retry, the token gate, the request
and round limits, and questions read from a bank file. For those the argument
is the diff: the only default-path code changes are that the run clock is read
once through a function, that the prompts are passed as an argument whose
default is the frozen text, and one `if` in the server that is false unless a
setting is on.

To write the stored snapshot again from `main`:

```sh
git worktree add --detach /tmp/main-wt origin/main
cp tests/mcp/default_path_snapshot.py /tmp/snapshot.py
(cd /tmp/main-wt && PYTHONPATH=/tmp/main-wt python /tmp/snapshot.py /tmp/default-path-main.json)
```

If `main` changes what a default run sends before the merge, the test fails
after the rebase. Then set `MAIN_COMMIT` in the test to the new commit and
write the snapshot again from it.

## Tests with each setting on

The normal CI run (`pytest tests/unit tests/mcp`) covers both sides: off (the
default-path test above) and on. Each "on" test sets the flag or the
environment variable inside the test (`monkeypatch.setenv` or the runner's
arguments), so CI needs no configuration change and none was made.

| Setting, switched on | Tests |
|---|---|
| `--system-prompt-date run` | `tests/unit/test_system_prompt_date.py`: date in both modes, taken once from the run clock, same in every request, multi-turn |
| `--system-prompt-version v2-both-families` | same file: `test_both_families_wording_...`, `test_wording_version_is_sent_and_recorded` |
| `--expect-run-date`, `--record-variant-settings` | same file: wrong date stops before any request and the right date runs; the settings are recorded without changing a request |
| `TEAM_AURORA_TOOL_DESCRIPTIONS=short-v1` | `tests/mcp/test_model_facing_variants.py`: shorter descriptions keep the required content, schemas keep every constraint and reject the same input |
| `TEAM_AURORA_RESULT_QUALIFICATIONS=in-description` | same file: every fixed qualification is in the description, nothing else in a result changes, result-specific caveats stay |
| `TEAM_AURORA_RESULT_FORMAT=compact-v1` | same file: no empty field or fixed note, every value kept, daily rows rebuild to the frozen rows, cached results unchanged |
| Each of the three, and all together | same file: `test_each_switch_on_changes_what_the_model_sees_and_off_restores_it` (on differs from the default; unset or empty equals it), errors equal under every variant, and the settings reach a real stdio server |
| Server settings through the runner | `tests/unit/test_system_prompt_date.py::test_variant_settings_reach_the_server_and_the_evidence` |

## The five changes

| Variant | Setting | What changes |
|---|---|---|
| `date` | runner `--system-prompt-date run` | The system prompt ends with `Today's date is YYYY-MM-DD (UTC).` The date is read once from the run clock when the run starts, so every request of the run carries the same date, even across midnight. Applies to both modes. |
| `wording` | runner `--system-prompt-version v2-both-families` | The MCP prompt names both tool families. The frozen prompt says "Team Aurora Global Solar Atlas tools" although the NASA POWER tools are sent too. The baseline prompt has no tool sentence and does not change. |
| `qualifications` | server `TEAM_AURORA_RESULT_QUALIFICATIONS=in-description` | A successful result no longer carries its fixed `limitations` sentences (the same text in every result of a tool). The tool description states them once. Status, reason, message, provisional flags, counts, coverage and the explanation stay in the result. |
| `schema` | server `TEAM_AURORA_TOOL_DESCRIPTIONS=short-v1` | Shorter tool and parameter descriptions (no worked examples, no description of the result layout) and no `title` keys in the schemas. Enums, required fields, patterns and limits are unchanged, so validation is the same. |
| `results` | server `TEAM_AURORA_RESULT_FORMAT=compact-v1` | Null and empty fields are left out, as are the fixed reconstruction notes of the 01A-216 formats (`shared_null_fields`, `derived_fields`, `reconstruct`, `rounding`, source pointers) and `schema_version` / `source_unit`. Daily rows give a field that is the same on every day once (`constant_fields`). `value: null` is kept, because there it is the answer. |

`all` is the five together. Errors are identical under every setting.

The runner passes the three server settings to the MCP server. When a run
uses a variant setting (or is given `--record-variant-settings`, as the frozen
control of the comparison is), it records them, with the run date and a hash
of the tools as sent, in the evidence settings (`config`), beside the prompt
text and prompt hash that every run already records:

```json
"system_prompt": "You can call Team Aurora Global Solar Atlas tools. ... Today's date is 2026-11-10 (UTC).",
"system_prompt_sha256": "…",
"system_prompt_version": "frozen",
"system_prompt_date": "run",
"run_date_utc": "2026-11-10",
"run_date_in_system_prompt": "2026-11-10",
"mcp_server_settings": {"TEAM_AURORA_TOOL_DESCRIPTIONS": "frozen (default)", "…": "…"},
"tools_sent_sha256": "…"
```

### Where each fixed qualification went

`src/mcp/tool_descriptions.py` (`QUALIFICATION_COVERAGE`) lists, for each of
the 23 limitation sentences the six value tools return, the words of the tool
description that state it. A test checks the table against the real results
and descriptions, for the frozen and the short descriptions. Most of the
sentences were already in the descriptions; only what was missing was added
(for example "~1 km grid-cell estimate", "land, grid connection, demand and
permits are not included", "days unavailable in the source are excluded, never
replaced by zero"). The NASA POWER daily description already said all three of
its sentences, so nothing was added to it.

## Offline token measurement (no model request)

Method, as in 01A-219 and 01A-220: every one of the 237 model requests of the
stored 01A-223 run (102-question sample, MCP mode, 3 November) was rebuilt
under each variant. The system prompt was replaced, the tool descriptions and
schemas were read from the server under the variant's settings, and each stored
tool call was executed again on the local server, so its result has the
variant's format. The model's own messages are kept as stored. Each rebuilt
request was rendered with the pinned Qwen3.6-35B-A3B chat template and counted
with its tokenizer.

Check of the method: the frozen variant rebuilt this way equals the server's
own `prompt_tokens` in 102 of 102 first requests on both machines.

| Variant | Total prompt tokens, Mac | Total, VM | Change vs frozen | Median per request | Median tool-result tokens | Tool schemas | System prompt |
|---|---:|---:|---:|---:|---:|---:|---:|
| `frozen` | 1,449,597 | 1,449,585 | +0 (+0.00 %) | 5609 | 1326 | 4785 | 41 |
| `date` | 1,453,863 | 1,453,851 | +4266 (+0.29 %) | 5627 | 1326 | 4785 | 59 |
| `wording` | 1,455,996 | 1,455,984 | +6399 (+0.44 %) | 5636 | 1326 | 4785 | 68 |
| `qualifications` | 1,482,044 | 1,482,032 | +32447 (+2.24 %) | 5745 | 1242 | 5006 | 41 |
| `schema` | 1,176,810 | 1,176,798 | -272787 (-18.82 %) | 4458 | 1326 | 3634 | 41 |
| `results` | 1,414,854 | 1,414,842 | -34743 (-2.40 %) | 5566 | 1092 | 4857 | 41 |
| `step-1-date` | 1,453,863 | 1,453,851 | +4266 (+0.29 %) | 5627 | 1326 | 4785 | 59 |
| `step-2-wording` | 1,460,262 | 1,460,250 | +10665 (+0.74 %) | 5654 | 1326 | 4785 | 86 |
| `step-3-qualifications` | 1,492,709 | 1,492,697 | +43112 (+2.97 %) | 5790 | 1242 | 5006 | 86 |
| `step-4-schema` | 1,221,107 | 1,221,095 | -228490 (-15.76 %) | 4644 | 1242 | 3860 | 86 |
| `all` | 1,186,223 | 1,186,211 | -263374 (-18.17 %) | 4599 | 864 | 3931 | 86 |

The first six rows are each one change against the frozen control. `step-1` to `all` add the
changes one after another (before and after each step). The Mac store is
`nasa-power-daily-20261021…`, the VM store `nasa-power-daily-20261027…` (the version of the stored
run); the totals differ by 12 tokens and every difference from frozen and every median is identical.

What the numbers say:

- **Short schemas are the large saving**: about 1,150 tokens off every request
  (tool schemas 4,785 to 3,634).
- **The date costs 18 tokens per request and the new wording 27.**
- **Moving the qualifications into the descriptions is a negative result for
  tokens.** Results get about 84 tokens smaller (median), but the descriptions
  grow by 221 tokens and are sent with every request, so the total rises by
  about 2 %. It only pays when a request carries three or more results, or if
  the endpoint caches the tool descriptions (the partner said some setups do;
  ours is not confirmed).
- **Compact results save about 2 % in total**: the median tool-result part
  falls from 1,326 to 1,092 tokens, and to 864 with the qualifications also
  moved; four reading notes add 72 tokens to the schemas.
- **All five together: about 18 % fewer prompt tokens**, slightly less than
  short schemas alone, because of the qualification text.

Limits of this measurement: it counts tokens only. The model was not asked
again, so it says nothing about answer quality, tool choice or runtime, and a
different prompt could lead the model to make different calls. The place-name
lists (26 labels in five tools) are still the largest part of the schemas and
were not shortened: they are what stops invalid place names (01A-115).

Files: `token-replay-mac/` and `token-replay-vm/` each hold `token-replay.md`
(the table) and `token-replay.json` (settings, hashes, per-variant numbers).
The replay also writes `token-replay-requests.csv` (every request under every
variant); those two files are archived, see "Archived evidence".

## Relative-date questions

`benchmark/relative_date_questions.csv` adds nine questions in the bank's
format, three each for "last month", "this year" and "the past 30 days"
(IDs R001 to R009, `relative_date = yes`). The question bank file itself is not
edited, because PR #136 (01A-179) is changing it.

Each `answer_spec` is a template with placeholders such as
`{last_month_start}`. `scripts/evaluation/relative_dates.py` fills them from
the run date and calculates the expected answer from our own data with
`compute_expected_answers.py`, as for the bank. The same question therefore
has a different expected answer on a different run date:

| Phrase | Meaning used |
|---|---|
| last month | the previous calendar month |
| this year | the calendar year of the run date |
| the past 30 days | the 30 days that end the day before the run date |

If a window ends after the latest stored day, the expected answer is a decline
(`unsupported / temporal_not_available`), never a value, because that is what
the tool returns. The resolved file also records the place, parameter and dates
a correct tool call uses (`resolved_windows`), which the comparison uses to
score whether the model asked for the right dates.

| ID | Question | Run date 2026-11-10 (VM store, through late October) | Run date 2026-08-15 (Mac store) |
|---|---|---|---|
| R001 | What was the average daily all-sky solar irradiance in Fairfax last month? | 2026-10-01 to 2026-10-31: decline (not stored yet) | 2026-07-01 to 2026-07-31: 5.741 |
| R002 | What was the highest daily maximum temperature in Richmond last month, and on which day? | 2026-10-01 to 2026-10-31: decline (not stored yet) | 2026-07-01 to 2026-07-31: 41.27 |
| R003 | On how many days last month did Norfolk get more than 1 mm of precipitation? | 2026-10-01 to 2026-10-31: decline (not stored yet) | 2026-07-01 to 2026-07-31: 16 |
| R004 | What was the mean air temperature in Fairfax in January this year? | 2026-01-01 to 2026-01-31: -2.0484 | 2026-01-01 to 2026-01-31: -2.0484 |
| R005 | Was July this year hotter on average than July last year in Berlin? | 2026-07-01 to 2026-07-31, 2025-07-01 to 2025-07-31: 20.7042, 20.1723 | 2026-07-01 to 2026-07-31, 2025-07-01 to 2025-07-31: 20.7042, 20.1723 |
| R006 | What was the highest daily all-sky solar irradiance in Phoenix in June this year? | 2026-06-01 to 2026-06-30: 8.9782 | 2026-06-01 to 2026-06-30: 8.9782 |
| R007 | What was the mean air temperature in Madrid over the past 30 days? | 2026-10-11 to 2026-11-09: decline (not stored yet) | 2026-07-16 to 2026-08-14: 28.407 |
| R008 | How many of the past 30 days had more than 1 mm of precipitation in Jakarta? | 2026-10-11 to 2026-11-09: decline (not stored yet) | 2026-07-16 to 2026-08-14: 0 |
| R009 | What was the lowest daily minimum temperature in Seattle in the past 30 days? | 2026-10-11 to 2026-11-09: decline (not stored yet) | 2026-07-16 to 2026-08-14: 8.62 |

The 15 August column only shows that the expected answers move with the run date: it uses a store
published later than that date. Files: `benchmark/relative-date-bank-2026-11-10-vm.csv`,
`-2026-11-10-mac.csv` and `-2026-08-15-mac.csv`.

## Live comparison (built, not run)

`scripts/evaluation/run_prompt_schema_variants.sh` runs, for each of `frozen`,
`date`, `wording`, `qualifications`, `schema`, `results` and `all`, the
benchmark questions of one batch and the nine relative-date questions, in MCP
mode, three repeats, one request at a time. It refuses to start unless
`CAMPAIGN_2_COMPLETE=yes` and `LIVE_COMPARISON_APPROVED_BY_MATT=yes` are set,
and loads the key only after every check has passed.

`python -m scripts.evaluation.prompt_schema_variants compare` then reports,
for each variant against the frozen control: prompt tokens, answer pass, tool
pass, overall pass, errors, model and tool time, the questions that went from
fail to pass and from pass to fail, and how many relative-date runs asked for
the right dates. It writes rows in the 01A-178 change-log format with a
suggested decision under rule 4 of that loop. A variant with a pass-to-fail,
or with no benefit, is reported as such, not dropped. It gives **no decision**
for a variant (and exits with an error) unless all of these hold; the checks
were added after the Astra reviews:

- the control and the variant were each made with their own settings (a
  problem in the control blocks every decision);
- both hold every intended benchmark question (`--ids-file`) and all nine
  relative-date questions of the committed template, each with the intended number of graded runs
  (`--repeats`), so a missing question or a run lost to an endpoint error
  cannot hide a regression;
- every relative-date run can be scored against the bank resolved for its own
  run date. The run script passes `--expect-run-date` to the runner, which
  stops before any request if midnight (UTC) has passed since the bank was
  resolved;
- a relative-date run counts as a pass only if it also asked for the expected
  dates: a good-looking answer about the wrong month is not a pass;
- the relative-date runs of a variant and of the control were made on the same
  UTC date (the run script runs them one after another against one bank), so
  both were asked about the same dates;
- no run (question and repeat) is recorded twice;
- every other recorded setting (model, request settings, repeats, timeout,
  limits, token gate, commit, GSA data source, published NASA POWER dataset
  version) is the same as the control's, and the relative-date runs of each
  version were all made on one date;
- every run records its NASA POWER dataset version, and the relative-date bank
  it is scored against was resolved against that same version.

A token-based suggestion ("fewer prompt tokens") is made only when every
answered request of the control and of the variant reported its prompt tokens;
otherwise the token result is reported as unknown.

Size of the run, for Matt's decision: on the 102-question sample (the 01A-223
run needed 237 requests and 31 minutes for one repeat) seven variants at three
repeats are about 5,000 requests plus about 600 for the relative-date
questions, roughly 11 to 12 hours of endpoint time. The full 277-question bank
is about 2.7 times that.

## Plan: rebuild the short schemas on 01A-178's final wording

`short-v1` was written from the tool descriptions on `main` at `1bc98e7`
(01A-178 metadata v1). 01A-178 is still iterating on that wording. When its
final wording is merged into `main`, and not before:

1. Rebase this branch on that `main`. It is not rebased now.
2. Write the default-path snapshot again from the new `main` and set
   `MAIN_COMMIT` in `tests/mcp/test_default_path_matches_main.py` (see "No
   effect on results"). The frozen default then is 01A-178's final wording.
3. Rebuild the short descriptions from the final wording as `short-v2` in
   `src/mcp/tool_descriptions.py`: same rule as v1 (drop worked examples and
   result-layout text, keep source, unit, temporal meaning, routing, the
   "Cannot answer" boundary and statuses). `short-v1` stays as measured, so
   its offline numbers remain reproducible.
4. Redo the same for the qualification text (`QUALIFICATIONS`,
   `QUALIFICATION_COVERAGE`) if 01A-178 changed the limitation sentences of
   the results; the coverage test in `tests/mcp/test_model_facing_variants.py`
   fails if a sentence is no longer stated in the description.
5. Run the offline token replay again and replace the pending change-log rows
   with rows for the rebuilt variants.

The live comparison (after Campaign 2) uses the rebuilt variants, so no live
run is spent on wording that 01A-178 has replaced.

## 01A-178 change log

Six pending rows were added to
`docs/mcp/01A-178-metadata-iterations/CHANGELOG.csv` (`v2.1-date` to
`v2.5-compact-results`, and `v2-all`), in its existing format. Their
fail-to-pass and pass-to-fail cells are empty and the decision says "pending
live comparison after Campaign 2" with the offline token result.

## Overlap with open pull requests (checked 10 November)

| PR | Overlap |
|---|---|
| No open PR for 01A-178 | Its merged work (metadata v1, change log) is reused, not repeated. |
| #113 (01A-209) | Also edits `scripts/integration/climategpt_mcp_nl.py` and its test file. Different functions; a textual merge conflict is possible. |
| #136 (01A-179) | Also edits the runner and its test file, `bank_cases.py` and `question_bank.csv`. The relative-date questions are in their own file for this reason. |
| #134 (01A-177), #105 (01A-171) | Documents only; no shared files. |
| #137, draft place-code branch | Other draft cards from the same meeting; no shared files. |

## Archived evidence

To keep the pull request small, the files below were moved out of the
repository, with their paths kept, to
`~/Desktop/Capstone/evidence-archive/wt-draft-system-prompt-date-schema-optimisation/`
on Matt's Mac. The folder will be uploaded to SharePoint; it is not there yet.
Nothing was deleted without a copy whose SHA-256 was checked. Kept here: this
README, the token summaries (`token-replay.md`, `token-replay.json`), the
relative-date questions and resolved banks, the latest Astra review and the
latest VM test log. The stored snapshot of `main`
(`tests/fixtures/mcp/default-path-main-1bc98e7.json`, 4,846 lines) stays
because the default-path test reads it.

Paths are under `docs/evaluation/draft-system-prompt-date-schema-optimisation/`.
The per-request CSVs can be written again with the replay command above; the
VM logs were never tracked by git (`*.log` is ignored) and only the latest is
now added.

| File | SHA-256 |
|---|---|
| `token-replay-mac/token-replay-requests.csv` | `6b72cc953821b09b88e0d8b16153b1b50493c5fc19b9f8c1c78cbc2bd6962dd3` |
| `token-replay-vm/token-replay-requests.csv` | `5746892c0a5dba4597bdf637303ad21a2c6de98fc381879f350cb3a684847541` |
| `astra-review-1.md` | `49c0fabec5f6000908497c7aaf47bb46c7d09a0379da6079b6f434283161b159` |
| `astra-review-2.md` | `04ef15843ababdd4461af2722355f4d352e64d63f27b47bda8e728b32c4e1325` |
| `astra-review-3.md` | `21606ef0868fc5e831e989d3a130073631a62f7b3c192008762a3aa2a99699ff` |
| `astra-review-4.md` | `1f957249c154aa12d3125189ca6a0dd5599e84391306414de01a4f205d15f8f9` |
| `astra-review-5.md` | `f7ce7198bffe0927be229ebcf22a0a78a07423248914bb517a7e90f931b7a6ce` |
| `astra-review-6.md` | `8dd5c4984889f473d94df4543ed634d038ffc6741f77f89184d1edd8107b5d9a` |
| `astra-review-7.md` | `4880a68d67762a3caaf7cdd1ebc8ddce4de892a328da71ec32b6b2c5b4932020` |
| `astra-review-8.md` | `05a5461a5d99c3caa292e1af5922d39f151267e2829b2719f96f95c224265063` |
| `astra-review-9.md` | `5ccf768ec8b8fdd0a6bf671fdd17c1d8dfabb0dd14646722e0fe0e22ab93bf70` |
| `vm/tests-10109c5.log` | `6bf274336a8c1f7a98e05fd8c3a165563cfdd446d97718bdcb9da1ac1efe0389` |
| `vm/tests-28efd18.log` | `878ada9175447561ec0aae1fc215c155c0c90367d8eb11fd4f00c4823192bc2b` |
| `vm/tests-2b2d5d2.log` | `05e2e8c7011004ceb135b96af27161d61453794306a5fd0b9a112c3c7b3e2d10` |
| `vm/tests-4b61868.log` | `2f15cffc699dcd552cb18ebc43f0b657c6c5fe58082f737c0e1403f9924cc093` |
| `vm/tests-7ffc256.log` | `66593464a99d3f4562d4c984c288b22d0e6d8ae76efbb07724ec554ba32ad1b4` |
| `vm/tests-ae062d1.log` | `a9b60769550213b2fdde71aca1c8123fc47f7fda725ba49e7b11b2af529f4972` |
| `vm/tests-bfd53f5.log` | `bec55a772764c85ce479be04006d60e56f295bf21316d949ff823c1c030310c3` |
| `vm/tests-e36e73c.log` | `57e3d8e90a6694d2c781133159b1ca7dd3ba4abef70d44d5dcc17d74d5823937` |
| `vm/tests-72fe63f.log` | `40a8a9b195e05886c616c5f2d6e4819b60f76cd2c10e702b94d641eadde837c3` |

## Exit criteria

- [x] System prompt includes the run date (UTC, ISO format) and names both tool families; the date and prompt hash are recorded in each run's evidence settings
  - Behind `--system-prompt-date run` and `--system-prompt-version v2-both-families`; the default stays the frozen Campaign 1 prompt.
- [x] Unit tests check that the date is present, comes from the run clock (testable with a fixed clock) and is the same for every request in a run
- [x] Relative-date questions ("last month", "this year", "the past 30 days") added or tagged in the benchmark, with expected answers that depend on the run date
- [x] Invariant qualifications moved from result text into the tool descriptions; empty fields and repeated provenance or limitation text removed; prompt tokens per request measured before and after each step
  - Behind server settings; measured offline by token replay (table above).
- [ ] Each variant (date, prompt wording, schema shortening, result compaction) compared one at a time on the expanded benchmark: tokens, answer pass, tool pass and runtime, with negative results reported; entries added to the 01A-178 change log
  - **Blocked until after Campaign 2.** Answer pass, tool pass and runtime need live ClimateGPT runs, which wait for the end of Campaign 2 and Matt's approval; they were not run. Done so far: the comparison harness and run script, the offline token comparison of each variant, and pending change-log rows.
- [ ] Unit tests passing in CI; pull request reviewed and merged after Campaign 1
  - Tests pass locally and on the Aurora VM (below). Review and merge come after Campaign 1.
- [ ] Verifier: @pshah33 (GitHub @DrPoojaShah)

## Verification

No ClimateGPT or other model request was sent. The table is for `6bbf06b`, the last commit that
changes code or tests (`vm/tests-6bbf06b.log`); later commits change only evidence files and this
README. The token replay was run at `4b61868`, and the later commits do not change what it measures.

| Check | Mac (Python 3.11.15) | Aurora VM (`~/venv-full`, Python 3.14.4, separate worktree) |
|---|---|---|
| `python -m pytest tests/unit tests/mcp -q` | 1314 passed | 1314 passed (`vm/tests-6bbf06b.log`; logs of earlier commits are archived) |
| `tests/mcp/test_default_path_matches_main.py` (default path equals `main`) | 11 passed, none skipped | 11 passed, none skipped |
| Tests with a setting on (`test_model_facing_variants.py`, `test_system_prompt_date.py`) | 39 and 12 passed | 39 and 12 passed |
| `flake8 src tests --count --select=E9,F63,F7,F82` | 0 | 0 |
| `black --check src tests scripts/mcp_validation` | 100 files unchanged | 100 files unchanged |
| Token replay, frozen equals server count on first requests | 102 of 102 | 102 of 102 |

New tests: `tests/mcp/test_default_path_matches_main.py` (11), `tests/unit/test_system_prompt_date.py` (12), `tests/mcp/test_model_facing_variants.py` (39),
`tests/unit/test_relative_dates.py` (12), `tests/unit/test_prompt_schema_variants.py` (26).

Commands (from the repository root; the tokenizer files are the two pinned 01A-220 files, from
revision `995ad96` of `Qwen/Qwen3.6-35B-A3B`, because the `main` branch of that repository changed
its `tokenizer_config.json` on 7 November and no longer matches the pin):

```sh
python -m pytest tests/unit tests/mcp -q
flake8 src tests --count --select=E9,F63,F7,F82 --statistics
black --check src tests scripts/mcp_validation

export NASA_POWER_STORE=/srv/team-aurora/data/nasa_power_sprint3
python -m scripts.evaluation.prompt_schema_variants replay \
  --tokenizer ~/01A-220-tokenizer/tokenizer.json \
  --chat-template ~/01A-220-tokenizer/tokenizer_config.json --out OUT_DIR
python -m scripts.evaluation.relative_dates --run-date 2026-11-10 \
  --store $NASA_POWER_STORE --out relative-date-bank-2026-11-10.csv
bash scripts/evaluation/run_prompt_schema_variants.sh   # refuses: PREFLIGHT FAILED (exit 2)
```

CI (`team-aurora/local-ci`): the runs on `014176d` and `2b2d5d2` failed in `tests/mcp/test_probe_gsa.py`
(a file this branch does not change) with `OSError: [Errno 28] No space left on device`. The variant
tests built a temporary NASA POWER store for every test (about 60 MB in all); `10109c5` builds it once.
The status of the latest commit is on the pull request.

Independent review: ChatGPT Astra (low effort, read-only) reviews the pull request after each push;
only its latest review is kept here (`astra-review-<round>.md`); the earlier ones are archived.

| Round | Reviewed commit | Astra's verdict | Action |
|---|---|---|---|
| 1 | `014176d` | Criteria 1 to 4 met; 5 not met (live comparison not run); 6 and 7 open. Three bugs in the comparison of live runs. | All three fixed with tests: coverage check, per-run-date banks, wrong-date answers not counted as passes. |
| 2 | `bfd53f5` | Same verdicts on the criteria. Four more defects in the comparison of live runs. | All four fixed with tests: an invalid control blocks every decision, wrong settings give no decision, coverage is checked against the intended questions and repeats, and the runner refuses a relative-date bank resolved for another date. |
| 3 | `e36e73c` | Same verdicts on the criteria. Three smaller defects in the comparison report. | All three fixed with tests: the nine relative-date questions are required from the committed template, a variant without its benchmark batch is reported instead of crashing, and the reported overall pass applies the date requirement (the grader's own count is kept beside it). |
| 4 | `ae062d1` | Same verdicts on the criteria. Two more defects in the comparison of live runs, and the note that the VM log was for an earlier commit. | Both fixed with tests: relative-date runs are paired with the control only on the same run date, and a run recorded twice blocks the decision. `vm/` now has the log of the last code commit. |
| 5 | `0732b7a` | Criteria 1 to 4 met; 5 not met (live comparison not run); 6 and 7 open. Two more defects in the comparison of live runs. Last line: NOT DONE, because of criterion 5. | Both fixed with tests in the next commit: relative-date runs of a version must all be on one date, and settings other than the variant's must equal the control's. Five rounds was the limit agreed at that time; rounds 6 to 9 later reviewed these two fixes. |
| 6 | `20a38c3` | Asked for by Matt on "no effect on results". No default-path difference from `main` found. Four findings: the default-path test was too narrow, its snapshot script called branch-only code, the token gate was not among the comparison's invariant settings, and this README overstated the test. | All four addressed: seven offline scenarios, a run of `main`'s own files on the same machine, the token gate added, and the limits of the test stated. |
| 7 | `ace3530` | Criteria 1 to 4 met, 5 blocked. Two defects in the comparison of live runs. | Both fixed with tests: the NASA POWER dataset version is recorded, must equal the control's and the bank's; a token result needs complete token counts. |
| 8 | `fbb835f` | Same verdicts. One defect: token completeness did not cover the relative-date runs; and the verification text was stale. | Fixed with a test; the verification table is for `72fe63f`. |
| 9 | `e04f451` | Criteria 1 to 4 met; 5, 6 and 7 blocked (live comparison after Campaign 2, review and merge, verifier). No defect of medium or higher severity. Last line: ALL MET EXCEPT VERIFIER AND MERGE. | One low finding (this history stopped at round 5), fixed here. |
| 10 | `e4fbf3b` | After the evidence trim and the added switch-on test: same verdicts, nothing regressed, no defect of medium or higher severity. Last line: ALL MET EXCEPT VERIFIER AND MERGE. | One low finding (the round 5 row read as if its fixes were still unreviewed), fixed here. |

Across the ten rounds Astra and the evidence here agree on every criterion: 1 to 4 met, 5 blocked
until the live runs (after Campaign 2), 6 and 7 open. All 17 defects it reported in code were in the
comparison of live runs (`prompt_schema_variants.py compare` and the run script), which has not been
used yet; none was in the prompt, the server settings, the relative-date questions or the token
replay. Every fix up to round 8 was seen by a later round; rounds 9 and 10 found nothing further in the code.
