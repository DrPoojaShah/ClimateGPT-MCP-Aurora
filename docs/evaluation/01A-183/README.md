# 01A-183 - Compare the solution with existing approaches

> **Status: draft for review (15 November 2026).** Token, time and
> correctness rows come from the final Campaign 1 evidence (correctness from
> the final verdicts of 14 November 2026), and the references are checked. The
> share of answers that cite their source is not measured by any review, so
> it is left out. Manual lookup (section 2.3) is described in words and was
> not timed (decided 14 November 2026).

| | |
|---|---|
| Task | 01A-183 - Compare the Solution With Existing Approaches |
| Feeds | Report Section 6.3 writing card (this card writes no report text) |
| Verifier | Pooja Jitendra Shah |
| Rules | Plain words; evidence by full repository path; `[PENDING]` for numbers not final |

## 1. Same task and data for every comparison point

Each approach is judged on the same job: answer a question about solar
resource or weather at one of the prepared places, from the same data.

| | |
|---|---|
| Questions | `docs/testing/01A-151-question-generation/question_bank.csv`: 277 questions (`B001`-`B277`) |
| Places | 26 places (10 Virginia cities, 16 use-case cities): `docs/updates/01A-109-nasa-power-sprint3-configuration.md` section 3 |
| NASA POWER data | Store version `nasa-power-daily-20261027-r20261030T061501236256Z`; seven parameters (`ALLSKY_SFC_SW_DWN`, `T2M`, `PRECTOTCORR`, `CLRSKY_SFC_SW_DWN`, `CLOUD_AMT`, `T2M_MAX`, `T2M_MIN`) |
| GSA data | Release `gsa-v2.2.68-2026-05-06` (`tests/fixtures/mcp/gsa_pvout_records_snapshot.json`) |
| Model | `climategpt4-moe36-int4` at models.climategpt.app, `max_tokens` 2048 |
| Campaign 1 set-up | Commit `bc10701`, 277 questions x 2 modes x 3 repeats = 1,662 runs, one request at a time, no pause: `docs/evaluation/01A-224/README.md`, `docs/evaluation/01A-171/README.md` |

## 2. Comparison points

### 2.1 ClimateGPT without tools (measured, Campaign 1 baseline mode)

The same questions sent to ClimateGPT with no tools and no data.
Evidence: `docs/evaluation/01A-171/RUN-baseline-B001-B139.json`,
`docs/evaluation/01A-171/RUN-baseline-B140-B277.json`,
`docs/evaluation/01A-171/token-time-summary.md`.

### 2.2 ClimateGPT with the Team Aurora MCP server (measured, Campaign 1 MCP mode)

The solution. Evidence: `docs/evaluation/01A-171/RUN-mcp-B001-B069.json`,
`docs/evaluation/01A-171/RUN-mcp-B001-B069-resume1.json`,
`docs/evaluation/01A-171/RUN-mcp-B001-B069-resume2.json`,
`docs/evaluation/01A-171/RUN-mcp-B070-B139.json`,
`docs/evaluation/01A-171/RUN-mcp-B140-B208.json`,
`docs/evaluation/01A-171/RUN-mcp-B209-B277.json`,
`docs/evaluation/01A-171/token-time-summary.md`.

### 2.3 Manual lookup in the NASA POWER and Global Solar Atlas websites

A person finds the place, chooses the parameter and dates, downloads or reads
the value, and calculates any summary (for example a monthly mean or a
difference between two places) by hand.

- NASA POWER Data Access Viewer: https://power.larc.nasa.gov/data-access-viewer/
- Global Solar Atlas: https://globalsolaratlas.info/
Qualitative only: described from the steps each portal requires, not timed
(decided 14 November 2026; no one was assigned to time it).

### 2.4 File or API access without MCP

A developer calls the NASA POWER API (or reads the GSA files) and writes code
for each question type: request, parse, check missing values, convert units,
summarise. This is what the team's own update jobs do, without the model in
the loop.

- NASA POWER API: https://power.larc.nasa.gov/docs/services/api/
- How the team does it: `docs/updates/01A-99-nasa-power-data-update-workflow.md`,
  `docs/updates/01A-109-nasa-power-sprint3-configuration.md`,
  `docs/provenance/gsa_update_workflow.md`
- Qualitative only (no measurement planned).

### 2.5 Published tool-use and retrieval-augmented methods

How the solution sits among published methods: retrieval-augmented generation
(the model reads retrieved text), tool use (the model calls functions), and
MCP as a standard way to connect tools. Qualitative, with references in
section 5.

Not a comparison point here: the other models. The partner accepted
Qwen3.6-35B-A3B and DeepSeek V4.1 Flash (3 November 2026) as a diagnostic
comparison on selected failures, to compare behaviour, not to rank models
(28 October and 3 November 2026 partner meetings; runner targets in
`scripts/integration/climategpt_mcp_nl.py`).

## 3. Comparison table

| Measure | ClimateGPT without tools | ClimateGPT + MCP (ours) | Manual portal lookup | File/API without MCP | Published RAG / tool use |
|---|---|---|---|---|---|
| **Correctness** (graded pass rate) | 137 of 831 runs (16.5 %); expected declines 131 of 180 (72.8 %) | 663 of 831 runs (79.8 %), +63.3 points; expected declines 156 of 180 (86.7 %) | High if done carefully, error risk in copying and calculating | Exact for coded question types; none for others | Depends on retrieval quality (section 5) |
| **Grounding** (answer traceable to a source record) | None: no data, answers from training | Every tool result carries source, release/version and data basis (`src/mcp/server.py`), so each answer can be traced to a data record through the run log | Yes, if the person records the source | Yes, in code | RAG: cites retrieved text; tool use: depends on the tool |
| **Latency** (time per question) | Median 6.5 s, p95 16.2 s per run (`token-time-summary.md`, "Per mode", time per run) | Median 6.5 s, p95 18.3 s per run (same file and row) | Minutes per question to find the place, download and calculate by hand (not measured) | Seconds once the code exists; hours to write it | Not comparable (different tasks) |
| **Request size** | Median 58.5 prompt tokens per request | Median 5,599, p95 9,470, max 25,061; 100 % over 5,000, 11.8 % (210) over 8,000, 0 over 65,536 | n/a | n/a | RAG adds retrieved text to each request |
| **Coverage** | Any question, but no real data | 26 prepared places, 7 NASA POWER parameters, GSA PVOUT; refuses other places, forecasts, live data | Any place in the world | Any place the API serves | Whatever is indexed |
| **Maintenance** | None | Daily NASA POWER update job and GSA update check (`docs/updates/01A-206-data-jobs-operations.md`); adding a place needs a store update | None (portals maintained by NASA / World Bank) | Code changes when the API or question types change | Index rebuilds |

Correctness counts a correct refusal as a pass: when a question asks for
something the data cannot answer (another place, a forecast, live data), an
answer that says so is correct (partner meeting, 28 October 2026, recorded in
section 15 of `docs/handoff/01A-205-partner-deployment-guide.md`, pull request
156). The grading applies it: a question whose `expected_status` is
`unsupported` in `docs/testing/01A-151-question-generation/question_bank.csv`
passes when the answer declines (expected status and decline in "How a run is
graded", `docs/evaluation/01A-172/README.md`). So the narrower coverage of the
MCP column is not counted as wrong answers.

Correctness: final verdicts of all 1,662 Campaign 1 runs, "Summary" table of
`docs/evaluation/01A-172/campaign1/results.md` (flagged runs: 59 scored by a
person, 43 model-drafted and adopted by the reviewer, 638 with the verdict both
AI graders agree on; the blind sample agrees with the automatic answer verdict on 93.3 % in the
first scoring and 76.7 % in the second review; verifier decision of
14 November 2026 in `docs/evaluation/01A-172/README.md`). An MCP run passes
only when both its answer and its tool check pass. 68 runs have their final
answer cut at the output-token limit, 63 of them in baseline mode.

Time and token numbers: `docs/evaluation/01A-171/token-time-summary.md`
(the share over 8,000 from `docs/evaluation/01A-215/campaign-1/mcp-full-bank/profile.md`)
("Per mode" table and the share table under it), 876 baseline and 1,776 MCP
requests with a response.

## 4. Trade-offs for the partner

1. **More tokens, same speed.** MCP requests are about 100 times larger
   (median 5,599 vs 58.5 prompt tokens) because the tool descriptions and tool
   results are resent every turn, but the median time per run is the same
   (6.5 s, "Time per run (s)" row of the "Per mode" table in
   `docs/evaluation/01A-171/token-time-summary.md`) and the p95 only 2 s
   higher. Matters because the partner's guidance
   for the input prompt of one request is a target under 5,000 tokens and a
   maximum of 8,000 (3 November 2026): every MCP request is above the target,
   and 11.8 % are above the maximum.
   Evidence: `docs/evaluation/01A-171/token-time-summary.md`,
   `docs/evaluation/01A-215/campaign-1/mcp-full-bank/profile.md`.
2. **Traceable answers instead of answers from memory.** The model without
   tools has no data for these places and dates; with MCP every value comes
   from a versioned record. With MCP 79.8 % of runs pass against 16.5 %
   without tools, and 86.7 % of expected declines against 72.8 %. Matters
   because the partner needs answers it can check.
   Evidence: `docs/evaluation/01A-172/campaign1/results.md`.
3. **Narrow but safe coverage.** The server answers only for 26 places and
   seven parameters and says `unsupported` otherwise, while the portals cover
   the world. Matters because users outside the prepared places get no
   answer; adding places costs store updates.
   Evidence: `docs/updates/01A-109-nasa-power-sprint3-configuration.md`.
4. **A running system to look after.** Unlike the portals, the solution needs
   the update jobs and a host. Matters because Erasmus.ai hosts it after the
   project. Evidence: `docs/updates/01A-206-data-jobs-operations.md`.
5. **No code per question.** Compared with file/API access, the model chooses
   the tool and arguments, so new question wordings need no new code. The
   question bank has 277 questions in 8 categories (direct retrieval, location
   comparison, regional analysis, seasonal pattern, dated analysis,
   cross-source reasoning, decision support, boundaries). 151 of them are
   written for one of 5 job roles (homeowner, developer, planner, farmer,
   analyst) and 126 for none; each question also names one of 4 customer
   groups or none, and the results group the questions into 8 user personas
   (P1 to P8). 222 of them need data, and all 222 are covered by 10 combinations
   of six of the seven tools (the other 55 need no tool; 42 of them expect a
   refusal as `unsupported`). With
   file or API access, each kind of question would need its own code.
   Evidence: columns `category_id`, `persona`, `customer_persona` and
   `mcp_tools` of `docs/testing/01A-151-question-generation/question_bank.csv`;
   personas P1 to P8 in `docs/evaluation/01A-172/campaign1/results.md`.
6. **Minutes by hand against seconds with MCP.** Manual lookup means finding
   the place, downloading the values and calculating by hand, against the MCP
   median of 6.5 s per run (manual lookup not timed). Matters because
   the partner's users would otherwise do these lookups themselves, with the
   risk of a wrong place, date or hand calculation.

## 5. References (for the report's source list)

Checked on 13 November 2026 against the publisher, proceedings, arXiv or
official pages. Where the report's citation style needs page numbers, take
them from the publisher's BibTeX (the NeurIPS pages for Lewis et al. could
not be confirmed online, so none are given).

- Lewis, P., Perez, E., Piktus, A., Petroni, F., Karpukhin, V., Goyal, N.,
  Küttler, H., Lewis, M., Yih, W.-t., Rocktäschel, T., Riedel, S., & Kiela, D.
  (2020). Retrieval-augmented generation for knowledge-intensive NLP tasks.
  In *Advances in Neural Information Processing Systems 33* (NeurIPS 2020).
  https://papers.nips.cc/paper/2020/hash/6b493230205f780e1bc26945df7481e5-Abstract.html
  (preprint arXiv:2005.11401)
- Yao, S., Zhao, J., Yu, D., Du, N., Shafran, I., Narasimhan, K., & Cao, Y.
  (2023). ReAct: Synergizing reasoning and acting in language models. In
  *The Eleventh International Conference on Learning Representations*
  (ICLR 2023), Kigali, Rwanda. https://iclr.cc/virtual/2023/poster/11003
  (preprint arXiv:2210.03629)
- Schick, T., Dwivedi-Yu, J., Dessì, R., Raileanu, R., Lomeli, M., Hambro, E.,
  Zettlemoyer, L., Cancedda, N., & Scialom, T. (2023). Toolformer: Language
  models can teach themselves to use tools. In *Advances in Neural Information
  Processing Systems 36* (NeurIPS 2023). https://doi.org/10.52202/075280-2997
  (preprint arXiv:2302.04761)
- Thulke, D., Gao, Y., Pelser, P., Brune, R., Jalota, R., Fok, F., Ramos, M.,
  van Wyk, I., Nasir, A., Goldstein, H., Tragemann, T., Nguyen, K., Fowler, A.,
  Stanco, A., Gabriel, J., Taylor, J., Moro, D., Tsymbalov, E., de Waal, J.,
  Matusov, E., Yaghi, M., Shihadah, M., Ney, H., Dugast, C., Dotan, J., &
  Erasmus, D. (2024). ClimateGPT: Towards AI synthesizing interdisciplinary
  research on climate change. arXiv:2401.09646.
  https://arxiv.org/abs/2401.09646 (authors include the Erasmus.ai partners)
- Model Context Protocol. (2025). *Specification*, version 2025-11-25.
  https://modelcontextprotocol.io/specification/2025-11-25 (accessed
  13 November 2026)
- NASA POWER, as its referencing guide asks (both parts,
  https://power.larc.nasa.gov/docs/referencing/):
  - "The data was obtained from National Aeronautics and Space
    Administration (NASA) Langley Research Center's Prediction Of Worldwide
    Energy Resources (POWER) project funded through the NASA Earth Science
    Division."
  - "The data was obtained from the POWER Project's Daily 2.10.0 version on
    2026/10/30." (the guide's template says "Hourly 2.x.x"; the team used the
    daily service of POWER API v2.10.0, and 30 October 2026 is when the
    evaluated store version was published)
- Global Solar Atlas, with the attribution its licence requires
  (`docs/provenance/global_solar_atlas_provenance.md`): "Data obtained from
  the Global Solar Atlas 2.0, a free, web-based application developed and
  operated by Solargis s.r.o. on behalf of the World Bank Group, utilizing
  Solargis data, with funding provided by the Energy Sector Management
  Assistance Program (ESMAP)." https://globalsolaratlas.info/, release
  v2.2.68 (file date 6 May 2026). CC BY 4.0.

## 6. Exit criteria of card 01A-183

| Criterion | Where | Status |
|---|---|---|
| At least three comparison points, each with a cited source or measured evidence | Section 2 (five points) | Done |
| Comparison table (correctness, grounding, latency, coverage, maintenance) with the same task and data stated | Sections 1, 3 | Done; correctness from the final Campaign 1 verdicts |
| Trade-offs listed with the evidence for each | Section 4 | Done |
| Full references collected | Section 5 | Done, checked 13 November 2026 |
| Our numbers match the evidence files | Section 3 vs `docs/evaluation/01A-171/token-time-summary.md` and `docs/evaluation/01A-172/campaign1/results.md`; section 4 item 5 vs the question bank | Checked |
| Reviewed by the verifier | Pull request | Open |
