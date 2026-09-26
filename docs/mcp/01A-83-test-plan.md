# 01A-83 — Catalogue and response-test preparation

Updated September 26, 2026. In Progress; synthetic assertion tests only.

## Verified inputs

Read the actual [01A-73 workbook](https://gmuedu.sharepoint.com/sites/Fall-2026-DAEN-690-001-GRP-TeamA2/Shared%20Documents/01A-73(usecases).xlsx), 34 questions, on September 25.
SHA256: `ed53601aa161277e401e5fbd581efa4559426db4527b4ad0a018729edb7cb77b`.
The fixture preserves source URL, hash and question text. Schema alignment targets
[PR #26](https://github.com/GMU-DAEN-Program/202670-001-Team-Aurora/pull/26)
merged baseline at main `2e67d5f`. D1/D2 decisions remain open.

| Case | Catalogue | Scope |
|---|---|---|
| Point | Q01 | Annual PVOUT value, query location and metadata |
| Comparison | Q04 | A-minus-B value, ordered IDs and both operand values |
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

Full synthetic records now pass the merged schema validator, including: source_id, source_version,
resolution_arcsec, temporal_interpretation, n_expected/n_valid/n_missing,
coverage, weighting, statistic and ordered comparison operands. The fixtures require every schema field and reject unknown fields, including
numeric substitutes hidden beside unavailable/null values. Comparison operand
values and locations are checked as separate evidence, outside the flat record.
Values 2, 4 and 3 and fixture-v1 are synthetic, not measured GSA values. The
30-arcsecond metadata is a test expectation, not evidence of a real tool call.
Reason strings match the merged vocabulary: forecast_not_available,
variable_not_in_source and below_agreed_threshold. They do not settle D1.

D1 status vocabulary and D2 sufficiency policy need team agreement. Do not
hard-code a coverage cutoff. Do not inherit PR26's universal 5% PVOUT uncertainty
rule: latest 01A-70 labels comparison thresholds unvalidated. Coverage here is
cell-count coverage, not percent of geographic area.

## Run and complete

Run `python -m pytest tests/unit -q`. Negative controls reject wrong metadata,
comparison direction, nonfinite/bool values, imputed NoData, inconsistent counts,
misleading coverage and numeric insufficient-data responses. Updated main brings
the shared Black configuration and VM CI setup into this branch.

Remaining: resolve open schema policies/reasons; replace synthetic expectations with independently
validated 01A-78 values; call Pranavi's actual 01A-81 tool; test full metadata,
monthly profiles and supported operations; record discrepancies and presentation
evidence; independent verification. Preparation does not close real-tool criteria.

## September 26 review corrections and Week 3 summary

The available-partial and insufficient-data Q09 fixtures deliberately share the
same 2/3 inputs. The former follows the merged baseline; the latter is a
hypothetical caller-agreed threshold outcome. It is not a second default policy
and no numerical coverage cutoff is adopted. All-missing (0/3/3) is always
unavailable/null. The count helper handles an empty selection with null coverage;
ADR-0002's area validator currently requires non-null coverage, so empty-area
serialization remains an explicit schema decision, not a claimed valid record.

Comparison order is fixed as fixture:A minus fixture:B. Swapping operands is a
different request and needs a correspondingly swapped independent case. Q31
asserts only which synthetic location has higher annual PVOUT; it cannot support
an EV-site feasibility recommendation.

Week 3 wording: “Seven catalogue questions have synthetic response assertions,
including NoData, unsupported forecast/current output, location, comparison and
aggregation checks. Full-record validation uses the merged schema. Actual GSA
tool calls and comparison with 01A-78 processed-output evidence remain pending.”

Validation on this iteration: 89 passed, 1 skipped (`tests/unit`); the skip is the
optional Parquet roundtrip because pyarrow is absent in this local environment.
This does not demonstrate real-tool behavior or replace the independent verifier.
