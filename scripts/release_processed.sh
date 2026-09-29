#!/usr/bin/env bash
# 01A-79 - build the Sprint 2 processed release and its checksum manifest.
# Run on the machine that holds the processed data (normally aurora), inside
# the repository clone, on branch 01A-79-data-dictionary:
#
#   PIPELINE_PROVENANCE=/path/to/reviewed-producer-run.json PROCESSED_DIR=/srv/aurora/data/processed/gsa bash scripts/release_processed.sh
#
# Optional: PIPELINE_CMD="python -m src.preprocessing.<entry point> --out $PROCESSED_DIR"
# runs the Task 4.2 pipeline first, only into a new/empty candidate destination.
# The command must honor PROCESSED_DIR; arbitrary external side effects cannot
# be rolled back by this wrapper. Without it the script expects the folder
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
  if [ -d "$PROCESSED_DIR" ] && [ -n "$(ls -A "$PROCESSED_DIR")" ]; then
    echo "refusing pipeline execution into a populated destination; use a fresh candidate directory"; exit 1
  fi
  echo "== running pipeline: $PIPELINE_CMD"
  bash -c "$PIPELINE_CMD"
fi

if [ ! -d "$PROCESSED_DIR" ] || [ -z "$(ls -A "$PROCESSED_DIR" 2>/dev/null)" ]; then
  echo "no processed files in $PROCESSED_DIR - run the pipeline first"; exit 1
fi

echo "== validate, stage and publish release metadata"
python -m src.preprocessing.processed_manifest release

echo "== verified. Review docs/provenance/processed_manifest.json and .md before committing."
echo "   Then copy $PROCESSED_DIR (including README.txt) to SharePoint Data > global-solar-atlas > processed/"
echo "   Verify that separate copy against the committed manifest before closing 01A-79."
