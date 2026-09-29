#!/usr/bin/env bash
# 01A-79 - build the Sprint 2 processed release and its checksum manifest.
# Run on the machine that holds the processed data (normally aurora), inside
# the repository clone, on branch 01A-79-data-dictionary:
#
#   PIPELINE_PROVENANCE=/path/to/reviewed-producer-run.json PROCESSED_DIR=/srv/aurora/data/processed/gsa bash scripts/release_processed.sh
#
# Optional: PIPELINE_CMD="python -m src.preprocessing.<entry point> --out $PROCESSED_DIR"
# runs the Task 4.2 pipeline first. Without it the script expects the folder
# to be filled already. Writes manifests and a release note; it does not commit
# or push. Review and commit the generated manifest explicitly.

set -euo pipefail
PROCESSED_DIR="${PROCESSED_DIR:-data/processed/gsa}"
export PROCESSED_DIR

# Check provenance before running a command or writing release files.
python - <<'PYCODE'
from src.preprocessing.processed_manifest import load_provenance
load_provenance()
PYCODE

if [ -n "${PIPELINE_CMD:-}" ]; then
  echo "== running pipeline: $PIPELINE_CMD"
  bash -c "$PIPELINE_CMD"
fi

if [ ! -d "$PROCESSED_DIR" ] || [ -z "$(ls -A "$PROCESSED_DIR" 2>/dev/null)" ]; then
  echo "no processed files in $PROCESSED_DIR - run the pipeline first"; exit 1
fi

echo "== coverage: dictionary vs src/schema/output_record.py, and every file column"
python -m src.preprocessing.check_dictionary_coverage --require-records

echo "== manifest"
python -m src.preprocessing.processed_manifest build

echo "== release note"
{
  echo "Team Aurora - Global Solar Atlas output records (ADR 0002 schema), Sprint 2 processed release"
  python - <<'PYCODE'
import json
from pathlib import Path
manifest = json.loads(Path("docs/provenance/processed_manifest.json").read_text())
print(f"Packaged {manifest['generated_at']} (task 01A-79).")
print(f"Declared producer pipeline commit: {manifest['pipeline_commit']}")
print(f"Packaging checkout commit: {manifest['packaging_commit']}")
print(f"Dataset version: {manifest['dataset_version']}")
print(f"Generation command/configuration: {manifest['generation_command']}")
print(f"Producer run evidence: {manifest['run_evidence']}")
print("Producer declarations require independent review; hashes do not prove execution.")
PYCODE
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

echo "== verified. Review docs/provenance/processed_manifest.json and .md before committing."
echo "   Then copy $PROCESSED_DIR (including README.txt) to SharePoint Data > global-solar-atlas > processed/"
echo "   Verify that separate copy against the committed manifest before closing 01A-79."
