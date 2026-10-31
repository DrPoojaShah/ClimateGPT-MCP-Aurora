# 01A-178 informal preview evidence (29-31 October 2026)

Evidence for the informal preview reported in the 01A-178 README (PR #109).
It is not the regression run, which comes after Campaign 1 (01A-171).

Run from the Mac in MCP mode with the ClimateGPT runner
(`scripts/integration/climategpt_mcp_nl.py --set pilot --repeats 3 --pause 2
--steps-out ...`), against a local copy of the NASA POWER store.

| File | Code | Questions | Grader summary |
|---|---|---|---|
| `control-main.json` | `main` at `c2ee606` (control) | P-B075, P-B078, P-B079, P-B158 | 12 runs: answer pass 12, overall pass 11, 9 flagged for review |
| `v1-P-B075.json` | first v1, `fb59e54` | P-B075 | 3 runs: overall pass 3, 3 flagged for review |
| `v1-P-B079.json` | first v1, `fb59e54` | P-B079 | 3 runs: overall pass 3 |
| `v1-P-B158.json` | first v1, `fb59e54` | P-B158 | 3 runs: answer pass 3, overall pass 2, 3 flagged for review |

Each file has a matching `-steps.json` step record (01A-210).

The v1 runs used the **first** v1 commit, `fb59e54`, whose GSA point result
limitations still contained the N kWp formula. One P-B075 run in
`v1-P-B075.json` added an unrequested, wrong yearly figure ("approximately
4,100-4,200 kWh/year" for 10 kWp; the correct value is about 15,000). That
finding led to `04b492d`, which keeps the formula in the tool description
only. The final v1 has not been run through ClimateGPT yet.

## P-B078 on the final v1 (VM, 31 October 2026)

On the Mac, the first v1 run of P-B078 recorded nothing: a tool call timed
out (`MCPError: Request 'tools/call' timed out`, 30 s client read timeout).
After PR #109 was merged, P-B078 was rerun on the Aurora VM from merged
`main` (`5291e28`, which also includes the 01A-212 store caching), against
the deployment store `/srv/team-aurora/data/nasa_power_sprint3`, with the same
options and 3 repeats. Before the run, the two tools the question can use
answered directly on the VM in 5.8 s (GSA point) and 11.6 s (NASA POWER
seasonal cycle).

| File | Code | Questions | Grader summary |
|---|---|---|---|
| `v1-final-P-B078.json` | merged `main`, `5291e28` | P-B078 | 3 runs: overall pass 3, 0 errors, 3 flagged for review |

All three runs called the GSA point tool once, reported 4.01 kWh/kWp/day and
said that this area-level value cannot confirm whether the specific roof is
suitable, naming shading, orientation and tilt, and roof structure; two also
named cost or incentives and permits. All recommended a site assessment.
Runs took 5 to 8 s; there was no timeout. In the 01A-155 pilot, P-B078 failed
3 times by making a roof-level decision from the ~1 km value.

Local folder paths in the `evidence_file` field of the step records were
replaced with the file names. No other content was changed, and the files
contain no keys.
