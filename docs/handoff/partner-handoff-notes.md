# Partner handoff notes: Team Aurora MCP server and evaluation

For Erasmus.ai. One page: what is delivered, how to run it, and what it cannot yet do, with measured numbers.

## 1. What is delivered

| Component | What it is | Where |
|---|---|---|
| MCP server | Seven read-only tools over Global Solar Atlas (GSA) and NASA POWER data, served over MCP Streamable HTTP | src/mcp/, docker/mcp/Dockerfile, docker-compose.mcp.yml |
| Test harness | Evaluation runner (with and without the tools) and the automated tests | scripts/integration/climategpt_mcp_nl.py, tests/ |
| Data and update jobs | GSA records for 26 prepared places and the Virginia area; NASA POWER daily store (7 parameters, 26 places, 2001 to late October 2026; version `nasa-power-daily-20261027-r20261030T061501236256Z`, frozen for both campaigns) and its daily update job (paused on the team VM since 30 October 2026; the partner runs it after handover) | data/, src/preprocessing/, docs/updates/ |
| Question bank | 277 questions with expected answers and criteria | docs/testing/01A-151-question-generation/question_bank.csv |
| Evaluation evidence | Campaign 1 (with and without MCP) and Campaign 2 (MCP only), frozen | docs/evaluation/01A-171/, 01A-172/, 01A-174/, 01A-182/ |
| Guides | Full deployment guide, Docker page, HTTP transport page | docs/handoff/01A-205-partner-deployment-guide.md, docs/mcp/01A-213-docker.md, docs/mcp/01A-214-http-transport.md |

## 2. How to run it

Linux host with Docker and the Compose v2 plugin. Run from the repository root. The NASA POWER store folder must be supplied (guide section 5).

Start the server and check it:

    docker compose -f docker-compose.mcp.yml up -d mcp-server
    curl -s http://127.0.0.1:8000/health

The server answers at http://HOST:8000/mcp. Connect any MCP host that supports Streamable HTTP, or check with the smoke test (guide section 7).

Run the evaluation (needs a ClimateGPT API key typed in the shell, never saved in a file; one request at a time; 65,536-token context limit):

    docker compose -f docker-compose.mcp.yml --profile harness run --rm harness \
      --mode mcp --bank docs/testing/01A-151-question-generation/question_bank.csv \
      --only B097 --out /app/out/sample.json --steps-out /app/out/sample-steps.json

Expected for question B097: 2.91 mm of rain in Harrisonburg on 10 May 2018. Full steps and runner options: guide sections 6, 7 and 10.

## 3. Results

| | Without MCP tools | With MCP tools |
|---|---|---|
| Campaign 1, final verdicts after human review (831 runs each) | 137 passed (16.5%) | 663 passed (79.8%) |
| Campaign 2, automatic grading only | not run | 701 of 831 passed (84.4%) |

- Campaign 1 was reviewed by people: 59 flagged runs were scored by a person and 20 of them changed (17 pass to fail, 3 fail to pass). On a blind sample of 30 answers the two human scorings agreed on 23 (76.7%); all 7 disagreements were MCP answers. Evidence: docs/evaluation/01A-182/README.md, docs/evaluation/01A-172/README.md, docs/evaluation/01A-172/campaign1/.
- Campaign 2 has no human review. Its figures are automatic and are not proof that the changes improved accuracy. Evidence: docs/evaluation/01A-174/README.md.
- The separate automatic token-size experiment used 87 selected Campaign 2 runs (243 requests) offline. It was closed as incomplete under the zero-over-8,000 stop rule; no live run was started, and the Campaign 1 and Campaign 2 headline results are unchanged. See [01A-267 experiment note](../evaluation/01A-token-size-experiment/README.md#01a-267-experiment-note).

## 4. Known limits (measured)

| Limit | Number | Evidence |
|---|---|---|
| Run time of a full 831-run campaign | 111.5 minutes, 51.5 above the one-hour guidance. About 97% of it is model time, associated with answer length (correlation about 0.98), not prompt length (about 0.3). This is an association, not proof of cause. | docs/evaluation/01A-174/README.md; docs/evaluation/01A-runtime-analysis/ |
| Request size | Campaign 2 median request 4,269 tokens (Campaign 1: 5,599), under the 5,000 guidance. 106 of 1,586 single-turn requests (6.7%) were above the 8,000 maximum, all in round 2 to 4. | docs/evaluation/01A-174/README.md; docs/evaluation/01A-runtime-analysis/summary.json (medians over all requests) |
| Answers that miss a required limit | 20 of 59 person-reviewed verdicts changed; the largest group (7 of 20) was an answer that missed a required limit or decision criterion. Proposed grader changes are not implemented. | docs/evaluation/01A-grader-improvements/ |
| Tool selection | Campaign 2 automatic tool pass: 797 of 831 runs (95.9%); Campaign 1: 806 of 831 runs (97.0%) | docs/evaluation/01A-174/README.md |
| Data coverage | 26 prepared places, the Virginia area, 7 NASA POWER parameters; no forecasts, no current generation, no arbitrary coordinates | README, guide section 14 |
| Security | No authentication at the MCP layer; a gateway in front is required | guide section 6 |
| Test harness | Accepts only the team's ClimateGPT endpoint and model | guide section 14 |

## 5. Where to start
README.md for the repository map, then docs/handoff/01A-205-partner-deployment-guide.md for set-up, then docs/evaluation/01A-182/README.md for the results.
