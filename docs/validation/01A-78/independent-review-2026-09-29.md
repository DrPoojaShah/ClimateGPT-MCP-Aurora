# Independent validation/release review — A83, September 29, 2026

Scope: MAT-145, reviewing A78's `9bb7e75`, `e450677` and `96bb5d3`, as integrated
by A95 at **`9e9c1379af33105f3244544616044c9e670b4178`**. A83 did not author
those changes. Review uses a separate worktree; previous server READY commits
and teammate/A95 branches are unchanged. No VM, deployment or publication by A83.

## Verdict and reproduced findings

Preparation needed corrections; final 77/79 acceptance is still unavailable.
Five new assertions failed on the pinned implementation (59 passed, 2 optional
PyArrow skips in the same focused run):

1. `processed_handoff.validate_handoff` accepted a conflicting manifest
   `dataset_version` or `generation_command` when the candidate/handoff agreed.
   Both declarations now match across manifest and handoff, alongside the producer
   commit. Synthetic fixture manifests now include the actual declared fields.
2. `processed_manifest.verify` accepted duplicate inventory entries and printed
   ALL PASS. It now rejects duplicate JSON keys/paths, malformed entry shapes,
   absolute/traversal paths, bad hashes, boolean/negative counts, inconsistent
   totals and missing producer declarations. External file symlinks fail.
3. A late Markdown write failure in `build` overwrote the previous JSON manifest.
   A late README write failure in the release script did the same. Metadata is
   now prepared and verified in memory, staged beside its destinations, then
   published with rollback for handled failures. Release note, JSON and Markdown
   are published together; no intermediate manifest replaces the accepted one.

Failure controls cover a bad release-note target, staging failure, a failure on
the last publication replace, and rollback storage failure. Successful rollback
restores prior note/manifests and removes temporary files. If storage also blocks
rollback, recovery backups are retained and the exception identifies them.
The optional pipeline command is rejected before execution if its destination is
already populated; use a fresh candidate directory and a command that honors it.

This is **single-writer, handled-failure protection**, not an atomic filesystem
snapshot across all files or a guarantee against power loss/SIGKILL. Keep producer
files stable during packaging and review recovery backups after an interrupted
publication. The wrapper cannot undo arbitrary external side effects of a caller's
shell command. Hash verification certifies supplied bytes against the reviewed
manifest, not the truth of a producer's execution declaration.

## Independent controls retained and extended

The full handoff gate rejects a Virginia state-polygon label, area weighting,
wrong bbox and wrong cell-selection semantics. The accepted raw reference remains
an unweighted bbox `[-83.68,36.54,-75.24,39.47]`, native cell centres, west/south
inclusive and east/north exclusive; 346,101 valid of 355,563 selected cells,
9,462 missing, count coverage 0.973388682174467. It is not a state-polygon or
area-weighted result. Existing controls reject jointly removing a point from
reference/candidate/bindings, duplicate reference names, missing/unpaired/duplicate
records, wrong values/coordinates and imputed NoData. All 26 point references plus
one matched area are required. No comparator weakening or new coverage threshold.

Run:

```sh
python -m pytest tests/unit/test_processed_handoff.py \
  tests/unit/test_processed_contract.py \
  tests/unit/test_gsa_validation_reference.py \
  tests/unit/test_processed_artefacts.py -q -rs
```

These tests synthesize disposable candidate records from independently recorded
references to test rejection behavior. They do **not** establish that Santhoshini's
final pipeline generated an artifact. The historical raw-reference notebook was
not rerun, and no final 77 candidate was invented. Black 26.1.0, fatal Flake8,
`bash -n scripts/release_processed.sh` and `git diff --check` are required checks.
Exact committed SHA and final counts are recorded in MAT-145 and agent-83.md.

## Concrete final 77 → 78 → 79 handoff checklist (local draft)

Live read September 29 about 14:13 UTC: 77/Santhoshini (`sbatchu3`) In Progress,
all criteria unchecked/no comments; 78/Matt (`jkope`) In Progress; 79/Bhuvan
(`bdamarla`) To Verify with artifact/checksum criterion still open. GitHub PR27
`6f463fff`, PR33 `6abac44d`, main `aea33668` unchanged at this review. Local search
found no final processed manifest/producer-run handoff; uninspected teammate
storage is not claimed empty. This checklist is not a sent team message.

- [ ] **77 producer:** supply a full producer commit, clean/dirty status, exact
  regenerate command and config, environment, dated execution log, output root,
  dataset version and complete relative inventory with byte counts/SHA256.
  Supply reviewed `PIPELINE_PROVENANCE` JSON with `pipeline_commit`,
  `dataset_version`, `generation_command`, `run_evidence`. Packaging HEAD is a
  separate field and cannot substitute for the producer commit.
- [ ] **77 source lineage:** identify archive, extracted raster and source-manifest
  paths/hashes, source version, CRS, unit and temporal meaning. Retain actual run
  evidence connecting those sources to outputs; copied declarations are insufficient.
- [ ] **77 geographic contract:** supply all 26 point records, including true
  Reykjavik NoData, plus one area aggregate with agreed bbox/polygon, selection,
  statistic, weighting, valid/missing counts and coverage. If geometry or weighting
  differs from the current bbox, 78 must create a matching independent reference.
- [ ] **78 candidate validation:** agree labels and create all 27 explicit record-ID
  bindings; run the gate against actual candidate bytes, its manifest, reviewed
  handoff and pinned independent evidence. Keep exact report hashes and stdout:

```sh
python -m src.validation.processed_handoff \
  --root "$CANDIDATE_ROOT" --manifest "$CANDIDATE_MANIFEST" \
  --handoff "$REVIEWED_HANDOFF" \
  --reference docs/validation/01A-78/reference.json \
  --source docs/provenance/gsa_manifest.json
```

- [ ] **78 discrepancies:** explain every failed comparison; independently
  reproduce raw point/area checks, preserve NoData, unit/resolution/temporal and
  source lineage. Retain executed notebook and reviewer identity/date/environment.
  Never replace the candidate with a projection of reference values to obtain green.
- [ ] **79 packaging:** verify actual fields against the accepted dictionary,
  schema/status semantics and limitations; reconcile every delivered format by
  record ID/value/metadata. After 78 passes, package the stable candidate:

```sh
PIPELINE_PROVENANCE="$REVIEWED_PRODUCER_RUN" \
  PROCESSED_DIR="$CANDIDATE_ROOT" bash scripts/release_processed.sh
```

- [ ] **79 review:** inspect release note and generated JSON/Markdown manifests,
  including producer versus packaging commits, dataset version, command/log and
  complete inventory. Commit only reviewed metadata through A95's publication
  workflow; no automatic commit, upload or main merge is performed by this script.
- [ ] **79 consumer copy:** after an authorized copy, point `PROCESSED_DIR` at the
  separate destination and run `python -m src.preprocessing.processed_manifest
  verify` from the checkout holding the reviewed manifest. Retain exact manifest
  SHA, output, exit code and verifier; source-folder verification alone is insufficient.
- [ ] **81/83/94/95 consumers:** reconcile the adapter with accepted final artifacts,
  execute real point/NoData and supported comparison/aggregation cases, and obtain
  CI and independent teammate evidence before final task acceptance.

YouTrack sources: [77](https://daencapstone.myjetbrains.com/youtrack/issue/01A-77),
[78](https://daencapstone.myjetbrains.com/youtrack/issue/01A-78),
[79](https://daencapstone.myjetbrains.com/youtrack/issue/01A-79).
