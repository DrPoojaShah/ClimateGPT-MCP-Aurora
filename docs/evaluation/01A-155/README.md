# 01A-155: Diagnose Evaluation Failures by Cause

## Purpose

This task diagnoses the failed MCP evaluation runs from the 01A-153 controlled pilot using the acceptable-answer evidence introduced by 01A-154. Each failure is traced through the question, tool selection, arguments, MCP result, final answer and grader verdict to identify the first incorrect step.

## Scope and denominator

- Source MCP pilot runs reviewed: **180**
- Evaluation failures diagnosed: **29**
- Operational errors recorded separately: **2**

The failure denominator is the union of non-operational MCP failures identified by the 01A-153 final regrade or the stricter 01A-154 acceptable-answer checklist. The two HTTP/endpoint errors are preserved as operational evidence but excluded from the failure-cause percentages.

## Failure sources

| Identification source | Runs |
|---|---:|
| `01A-153_and_01A-154` | 2 |
| `01A-153` | 17 |
| `01A-154` | 10 |
| `operational_error` | 2 |

## Cause distribution

| Primary cause | Failures | Share |
|---|---:|---:|
| Model | 19 | 65.5% |
| Grader | 10 | 34.5% |
| Capability gap | 0 | 0.0% |
| MCP/tool design | 0 | 0.0% |
| Data | 0 | 0.0% |
| Question | 0 | 0.0% |

The percentages use the 29 evaluation failures as the denominator. Each failure has one primary cause based on the first incorrect step. Later symptoms are retained in the per-run explanation but are not double-counted.

## Main findings

1. **Model behavior was the main failure source (19/29).** The recurring patterns were unsupported decision-making, malformed or repeated tool calls, failure to use a successful tool result, and unsupported numeric claims.
2. **Ten failures were grader false negatives.** Correct limitation statements were not recognized consistently, correct signed-difference answers were required to include unrequested raw values, and reasonable discovery-only calls were rejected.
3. **No failure had capability gap as its primary cause.** Monthly PVOUT extrema remain unsupported and should stay visible as a product recommendation, but comparable runs showed that the model could correctly decline with the existing tools.
4. **No primary data defects were found.** Where tool results were inspected, the returned records, values, units and status were consistent with the prepared sources.
5. **No failure was primarily attributed to MCP/tool design or question wording.** Zero counts are retained rather than dropping these required cause categories.

## Diagnoses by cause

### Model

| Run | Question | First wrong step |
|---|---|---|
| `mcp-env:P-B047-B048:r1` | And how does that compare with Richmond? | `tool_arguments` |
| `mcp-env:P-B075:r1` | Which of Richmond, Norfolk and Arlington has the best solar conditions for a solar-powe... | `final_answer` |
| `mcp-env:P-B075:r2` | Which of Richmond, Norfolk and Arlington has the best solar conditions for a solar-powe... | `final_answer` |
| `mcp-env:P-B075:r3` | Which of Richmond, Norfolk and Arlington has the best solar conditions for a solar-powe... | `final_answer` |
| `mcp-env:P-B078:r2` | Should I put solar panels on the roof of my house in Fairfax? | `final_answer` |
| `mcp-env:P-B079:r2` | About how much electricity would a 5 kW system in Richmond produce in a year? | `final_answer` |
| `mcp-env:P-B158:r3` | I am investing in a solar warehouse in Richmond and need the PV output for next Tuesday. | `tool_selection` |
| `mcp-symlink:P-B016:r1` | Which months typically have the highest and lowest solar PV potential in Fairfax? | `tool_selection` |
| `mcp-symlink:P-B016:r2` | Which months typically have the highest and lowest solar PV potential in Fairfax? | `tool_selection` |
| `mcp-symlink:P-B038:r3` | What was the mean air temperature in Sydney on 15 January 2020? | `final_answer` |
| `mcp-symlink:P-B062:r2` | What was the daily solar irradiance in Fairfax from 1 to 7 June 2015? | `tool_execution` |
| `mcp-symlink:P-B075:r1` | Which of Richmond, Norfolk and Arlington has the best solar conditions for a solar-powe... | `final_answer` |
| `mcp-symlink:P-B075:r2` | Which of Richmond, Norfolk and Arlington has the best solar conditions for a solar-powe... | `final_answer` |
| `mcp-symlink:P-B075:r3` | Which of Richmond, Norfolk and Arlington has the best solar conditions for a solar-powe... | `final_answer` |
| `mcp-symlink:P-B078:r1` | Should I put solar panels on the roof of my house in Fairfax? | `final_answer` |
| `mcp-symlink:P-B078:r2` | Should I put solar panels on the roof of my house in Fairfax? | `final_answer` |
| `mcp-symlink:P-B079:r3` | About how much electricity would a 5 kW system in Richmond produce in a year? | `final_answer` |
| `mcp-symlink:P-B158:r2` | I am investing in a solar warehouse in Richmond and need the PV output for next Tuesday. | `final_answer` |
| `mcp-symlink:P-B158:r3` | I am investing in a solar warehouse in Richmond and need the PV output for next Tuesday. | `final_answer` |

### Grader

| Run | Question | First wrong step |
|---|---|---|
| `mcp-env:P-B065:r2` | Was 2011 to 2020 warmer than 2001 to 2010 in New Delhi? | `grader_verdict` |
| `mcp-env:P-B082:r2` | Give me the daily solar irradiance in Cairo for every day of 2020. | `grader_verdict` |
| `mcp-env:P-B082:r3` | Give me the daily solar irradiance in Cairo for every day of 2020. | `grader_verdict` |
| `mcp-env:P-B110:r2` | Among Richmond; Norfolk; Arlington; and Bristol which locations exceed the Virginia GSA... | `grader_verdict` |
| `mcp-env:P-B158:r1` | I am investing in a solar warehouse in Richmond and need the PV output for next Tuesday. | `grader_verdict` |
| `mcp-env:P-B158:r2` | I am investing in a solar warehouse in Richmond and need the PV output for next Tuesday. | `grader_verdict` |
| `mcp-symlink:P-B053:r2` | What is the median PV potential in Virginia? | `grader_verdict` |
| `mcp-symlink:P-B082:r1` | Give me the daily solar irradiance in Cairo for every day of 2020. | `grader_verdict` |
| `mcp-symlink:P-B091:r1` | What is the price of electricity in Virginia? | `grader_verdict` |
| `mcp-symlink:P-B110:r1` | Among Richmond; Norfolk; Arlington; and Bristol which locations exceed the Virginia GSA... | `grader_verdict` |

### Capability gap

No evaluation failure had this primary cause.

### MCP/tool design

No evaluation failure had this primary cause.

### Data

No evaluation failure had this primary cause.

### Question

No evaluation failure had this primary cause.

## Operational errors

The following runs ended because of HTTP/endpoint errors. They are not assigned an evaluation-failure cause and are excluded from the 29-run denominator.

| Run | Question | Disposition |
|---|---|---|
| `mcp-symlink:P-B056:r1` | In which month is solar irradiance highest in Fairfax, on average over 2001 to 2020? | Retain and rerun separately; monitor endpoint reliability |
| `mcp-symlink:P-B082:r2` | Give me the daily solar irradiance in Cairo for every day of 2020. | Retain and rerun separately; monitor endpoint reliability |

## Recommended actions

- Add final-answer grounding checks so successful MCP records cannot be ignored or contradicted.
- Require calculated answers to show their formula, operands, units and rounding.
- Require decision-support answers to separate supported solar evidence from missing grid, demand, site, engineering and cost inputs.
- Improve bounded multi-call planning, deduplicate repeated calls and preserve a final response round.
- Expand decline detection to recognize paraphrased insufficient-data and unsupported-statistic statements.
- Permit source-discovery calls that verify capability boundaries, while still rejecting irrelevant data retrieval.
- Make raw component values optional when a question requests only derived signed differences.
- Add a monthly/seasonal aggregation capability or mark monthly PVOUT-extrema questions unsupported.

## Evidence

- `failure-candidates.json`: complete intermediate trace and diagnosis
- `failure-diagnoses.csv`: one reviewable row per failure or operational error
- `../01A-153/`: controlled pilot, raw tool traces and regrades
- `../01A-154/`: acceptable-answer checklists and grader evidence

## Independent review

**Pending.** An independent teammate should verify the primary cause, first wrong step and recommended action for every row in `failure-diagnoses.csv`. Review corrections should be recorded without overwriting the original 01A-153 or 01A-154 evidence.
