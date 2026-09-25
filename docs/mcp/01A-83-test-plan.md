# 01A-83 — Catalogue and response-test preparation

Updated September 25, 2026. In Progress; synthetic assertion tests only.

## Verified inputs

Read the actual [01A-73 workbook](https://gmuedu.sharepoint.com/sites/Fall-2026-DAEN-690-001-GRP-TeamA2/Shared%20Documents/01A-73(usecases).xlsx), 34 questions, on September 25.
SHA256: `ed53601aa161277e401e5fbd581efa4559426db4527b4ad0a018729edb7cb77b`.
The fixture preserves source URL, hash and question text. Schema alignment targets
[PR #26](https://github.com/GMU-DAEN-Program/202670-001-Team-Aurora/pull/26)
commit `e7d71ade966182b6bb7e8b1140c8928eeb133677`, still proposed.

| Case | Catalogue | Scope |
|---|---|---|
| Point | Q01 | Annual PVOUT value and metadata |
| Comparison | Q04 | A-minus-B value and ordered operand IDs |
| Partial aggregation | Q09 | Valid-only mean, counts and cell coverage |
| NoData | Q28 | Reykjavik unavailable/null semantics |
| Unsupported forecast | Q29 | No forecast fabricated from GSA |
| Current output | Q30 | No instantaneous generation claim |
| EV solar component | Q31 | Annual comparison component only; monthly seasonality and overall site feasibility remain untested |
| Insufficient aggregation | Q09 | Explicit insufficient_data/null; no invented threshold |
| Invalid coordinates | Supplemental | Not falsely assigned a catalogue ID |

Q23 now asks for NASA POWER historical-week data. It is not used as a blanket
unsupported question; GSA-only daily/history rejection remains a supplemental
future integration case. Q31's catalogue says partially supported; PR23's fitness
assessment calls the solar component supported. Preserve that scope distinction.

## Contract decisions and limits

Field names now follow the proposed flat schema: source_id, source_version,
resolution_arcsec, temporal_interpretation, n_expected/n_valid/n_missing,
coverage, weighting, statistic and ordered comparison operands. The fixtures
assert a semantic subset, not every required schema field or serialization.
Values 2, 4 and 3 and fixture-v1 are synthetic, not measured GSA values. The
30-arcsecond metadata is a test expectation, not evidence of a real tool call.
Reason strings for errors/unsupported outcomes remain provisional.

D1 status vocabulary and D2 sufficiency policy need team agreement. Do not
hard-code a coverage cutoff. Do not inherit PR26's universal 5% PVOUT uncertainty
rule: latest 01A-70 labels comparison thresholds unvalidated. Coverage here is
cell-count coverage, not percent of geographic area.

## Run and complete

Run `python -m pytest tests/unit -q`. Negative controls reject wrong metadata,
comparison direction, nonfinite/bool values, imputed NoData, inconsistent counts,
misleading coverage and numeric insufficient-data responses. Updated main brings
the shared Black configuration and VM CI setup into this branch.

Remaining: agree schema/reasons; replace synthetic expectations with independently
validated 01A-78 values; call Pranavi's actual 01A-81 tool; test full metadata,
monthly profiles and supported operations; record discrepancies and presentation
evidence; independent verification. Preparation does not close real-tool criteria.
