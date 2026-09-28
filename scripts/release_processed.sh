#!/usr/bin/env bash
# 01A-79 - build the Sprint 2 processed release and its checksum manifest.
# Run on the machine that holds the processed data (normally aurora), inside
# the repository clone, on branch 01A-79-data-dictionary:
#
#   PROCESSED_DIR=/srv/aurora/data/processed/gsa bash scripts/release_processed.sh
#
# Optional: PIPELINE_CMD="python -m src.preprocessing.<entry point> --out $PROCESSED_DIR"
# runs the Task 4.2 pipeline first. Without it the script expects the folder
# to be filled already. Nothing here pushes; review the commit, then push.

set -euo pipefail
PROCESSED_DIR="${PROCESSED_DIR:-data/processed/gsa}"
export PROCESSED_DIR

if [ -n "${PIPELINE_CMD:-}" ]; then
  echo "== running pipeline: $PIPELINE_CMD"
  bash -c "$PIPELINE_CMD"
fi

if [ ! -d "$PROCESSED_DIR" ] || [ -z "$(ls -A "$PROCESSED_DIR" 2>/dev/null)" ]; then
  echo "no processed files in $PROCESSED_DIR - run the pipeline first"; exit 1
fi

echo "== coverage: dictionary vs src/schema/output_record.py, and every file column"
python -m src.preprocessing.check_dictionary_coverage

echo "== manifest"
python -m src.preprocessing.processed_manifest build

echo "== release note"
COMMIT=$(git rev-parse --short HEAD)
{
  echo "Team Aurora - Global Solar Atlas output records (ADR 0002 schema), Sprint 2 processed release"
  echo "Generated $(date -u +'%Y-%m-%d %H:%M UTC') from pipeline commit $COMMIT (task 01A-79)."
  echo "Files, sizes, row counts and SHA-256 sums: docs/provenance/processed_manifest.md in the repository."
  echo "Record schema: docs/adr/0002-generic-output-schema.md and src/schema/output_record.py."
  echo "Field definitions and reading rules: docs/data_dictionary/ in the repository."
  echo "Limitations: docs/limitations/gsa_pvout_limitations.md."
  echo
  echo "Attribution (required with any value shown to a user):"
  echo "Obtained from the Global Solar Atlas 2.0, a free, web-based application developed and operated by Solargis s.r.o. on behalf of the World Bank Group, utilizing Solargis data, with funding provided by the Energy Sector Management Assistance Program (ESMAP)."
  echo
  echo "Row counts:"
  python - <<'PY'
import json
for e in json.load(open("docs/provenance/processed_manifest.json"))["files"]:
    print(f"  {e['file']}: {e['rows'] if e['rows'] is not None else 'n/a'} rows, {e['bytes']:,} bytes")
PY
} > "$PROCESSED_DIR/README.txt"
cat "$PROCESSED_DIR/README.txt"

echo "== manifest again, so README.txt is covered too"
python -m src.preprocessing.processed_manifest build

echo "== verify the folder against the manifest"
python -m src.preprocessing.processed_manifest verify

git add docs/provenance/processed_manifest.json docs/provenance/processed_manifest.md
git commit -m "01A-79: Add processed artefacts manifest for the Sprint 2 release" || echo "manifest unchanged; nothing to commit"
echo "== done. Push with: git push origin HEAD:01A-79-data-dictionary"
echo "   then copy $PROCESSED_DIR (including README.txt) to SharePoint Data > global-solar-atlas > processed/"
