# 01A-167 — End-to-end step recording for the ClimateGPT + MCP evaluation

YouTrack: https://daencapstone.myjetbrains.com/youtrack/issue/01A-167

Status: preparation. This branch adds the recording format only. The runner change and the evaluation run come later.

## Why

Until now, the answer bank (CSV) and the Python grader only checked the selected tool and the final answer. For the end-to-end evaluation, the team also records the steps in between for every question in the test bank, so reviewers can see where a wrong answer started.

## What is recorded

The steps follow the workflow figure ("MCP Workflow with Recorded Steps (ClimateGPT)", adapted from Venkata (2025), *MCP Client-Agent Architecture*, DEV Community).

| Step | Field in the JSON | Content |
|---|---|---|
| 1 | `step_1_user_query` | Original question and timestamp |
| 3 | `step_3_tools_list` | Tools the MCP server offers, with the count (e.g. 7/7) |
| 5 | `step_5_tool_selection` | Tool(s) ClimateGPT chose, the arguments, `finish_reason` and the model's stated reasoning for each round |
| 7 | `step_7_tool_response` | What each tool returned, and any error |
| 10 | `step_10_final_response` | Final answer sent to the user |

Each record also keeps the existing automatic grade (`automatic_grade`) and has a `human_evaluation` block: one verdict (`pass`, `fail` or `n/a`) and a notes field per step, plus an overall verdict and the step where it failed. The runner fills the steps. Reviewers fill only `human_evaluation`.

Template: [`e2e_step_record_template.json`](e2e_step_record_template.json). The run results get one file per run, `e2e-<date>-NN.json`, in this folder.

## Why ClimateGPT chose or skipped a tool

The ClimateGPT endpoint (`climategpt4-moe36-int4`, OpenAI-compatible, served by vLLM) returns a `reasoning_content` field next to `content` and `tool_calls`. That field contains the model's own explanation of its decision. A live request on October 26, 2026 (Fairfax PV question, two tools offered) returned `finish_reason: tool_calls`, called `get_global_solar_atlas_annual_pv_power_potential_at_location` with `{"latitude": 38.85, "longitude": -77.31}`, and gave this reasoning:

> "The get_global_solar_atlas_annual_pv_power_potential_at_location tool is designed to provide the PVOUT (PV power potential in kWh/kWp) which directly answers this question."

How it is used:

- `model_reasoning` stores `reasoning_content` for each round. If no tool is called, `no_tool_called_reason` stores the same text.
- The API returns no separate reason code. The only structured signal is `finish_reason` (`tool_calls` or `stop`).
- The reasoning is the model's self-report, written in the same reply as the decision. It helps the human reviewer, but it does not prove the cause. Reviewers mark `reasoning_sound` in step 5.
- The model is not asked "why didn't you use the tool?" afterwards, because a follow-up answer is a justification written after the fact.

## Still to do

- Extend `scripts/integration/climategpt_mcp_nl.py` so it writes this format. At the moment it drops `reasoning_content` on purpose (01A-119/121); this task changes that for evaluation runs only. Keys, headers and tool-call IDs still stay out.
- Run the question bank (`docs/testing/01A-166-question-bank-expansion/question_persona_application_250.csv`), one request at a time against the shared instance.
- Run the human evaluation and summarise the results by step.
