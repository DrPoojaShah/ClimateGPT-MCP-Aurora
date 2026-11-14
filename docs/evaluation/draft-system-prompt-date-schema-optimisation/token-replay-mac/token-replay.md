# Offline token replay of the prompt and schema variants

No model request was sent. Source: `docs/evaluation/01A-223/01A-223-mcp-20261103-steps.json` (237 requests). Run date in the dated prompts: 2026-11-03. NASA POWER store: `nasa-power-daily-20261021-r20261024T061501681212Z`. Host: macOS 15.7.4, Python 3.11.15.

Check of the counting: the frozen variant rebuilt here equals the server's own `prompt_tokens` in 102 of 102 first requests (no tool result yet) and in 102 of 237 requests overall; later requests differ where the result format or the store changed after the stored run.

| Variant | Requests | Total prompt tokens | vs frozen | Median per request | Median, no tool result | Median, with tool results | Median tool-result tokens | System prompt | Tool schemas |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `frozen` | 237 | 1,449,597 | +0 (+0.00 %) | 5609 | 5067.0 | 6571 | 1326 | 41 | 4785 |
| `date` | 237 | 1,453,863 | +4266 (+0.29 %) | 5627 | 5085.0 | 6589 | 1326 | 59 | 4785 |
| `wording` | 237 | 1,455,996 | +6399 (+0.44 %) | 5636 | 5094.0 | 6598 | 1326 | 68 | 4785 |
| `qualifications` | 237 | 1,482,044 | +32447 (+2.24 %) | 5745 | 5288.0 | 6623 | 1242 | 41 | 5006 |
| `schema` | 237 | 1,176,810 | -272787 (-18.82 %) | 4458 | 3916.0 | 5420 | 1326 | 41 | 3634 |
| `results` | 237 | 1,414,854 | -34743 (-2.40 %) | 5566 | 5139.0 | 6417 | 1092 | 41 | 4857 |
| `step-1-date` | 237 | 1,453,863 | +4266 (+0.29 %) | 5627 | 5085.0 | 6589 | 1326 | 59 | 4785 |
| `step-2-wording` | 237 | 1,460,262 | +10665 (+0.74 %) | 5654 | 5112.0 | 6616 | 1326 | 86 | 4785 |
| `step-3-qualifications` | 237 | 1,492,709 | +43112 (+2.97 %) | 5790 | 5333.0 | 6668 | 1242 | 86 | 5006 |
| `step-4-schema` | 237 | 1,221,107 | -228490 (-15.76 %) | 4644 | 4187.0 | 5522 | 1242 | 86 | 3860 |
| `all` | 237 | 1,186,223 | -263374 (-18.17 %) | 4599 | 4258.0 | 5474 | 864 | 86 | 3931 |
