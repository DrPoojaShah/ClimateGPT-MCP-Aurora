#!/usr/bin/env bash
# 01A-79 - package the Sprint 2 processed release and its checksum manifest.
# Run inside the repository clone, after the 01A-77 pipeline has run:
#
#   python -m src.preprocessing.raster_pipeline
#   bash scripts/release_processed.sh
#
# The pipeline writes flat to data/processed/ (gsa_pvout_records.json, .csv,
# .metadata.json, .geojson, .run.json). data/processed/ also holds the 01A-64
# pilot files, so the script copies the five pipeline files into a separate
# release folder, PROCESSED_DIR (default data/processed/gsa), and checks and
# hashes that folder only.
#
# Optional:
#   PIPELINE_CMD="python -m src.preprocessing.raster_pipeline"  run the pipeline first
#   PIPELINE_OUTPUT_DIR=<dir>   where the pipeline wrote its files (default data/processed)
#   PRODUCER_COMMIT=<sha>       commit of the pipeline that produced the records
#
#   ALLOW_REPROCESS=1           replace a release of the same dataset_version (pipeline fix);
#                               the current release is archived first
#
# Versioning (01A-93): before anything is replaced, src.preprocessing.gsa_versioning
# compares the new output with the current release. Identical records: the script
# stops with "no change" and replaces nothing. A new dataset_version: the current
# release and its committed manifest are first copied to data/processed/gsa_releases/
# and verified. Same dataset_version with different records: refused unless
# ALLOW_REPROCESS=1. The installed release is added to
# docs/provenance/gsa_release_history.json.
#
# Writes the manifest, the release note and the history entry; it does not commit or push.

set -euo pipefail
PIPELINE_OUTPUT_DIR="${PIPELINE_OUTPUT_DIR:-data/processed}"
PROCESSED_DIR="${PROCESSED_DIR:-data/processed/gsa}"
RELEASE_FILES=(
  gsa_pvout_records.json
  gsa_pvout_records.csv
  gsa_pvout_records.metadata.json
  gsa_pvout_records.geojson
  gsa_pvout_records.run.json
)
export PROCESSED_DIR

if [ -n "${PIPELINE_CMD:-}" ]; then
  echo "== running pipeline: $PIPELINE_CMD"
  bash -c "$PIPELINE_CMD"
fi

echo "== staging the release in $PROCESSED_DIR"
for f in "${RELEASE_FILES[@]}"; do
  if [ ! -f "$PIPELINE_OUTPUT_DIR/$f" ]; then
    echo "missing $PIPELINE_OUTPUT_DIR/$f - run the pipeline first"; exit 1
  fi
done
ARCHIVED=""
if [ "$(cd "$PIPELINE_OUTPUT_DIR" && pwd)" != "$(mkdir -p "$PROCESSED_DIR" && cd "$PROCESSED_DIR" && pwd)" ]; then
  echo "== versioning: compare the new output with the current release (01A-93)"
  set +e
  PUBLISH_OUT=$(python -m src.preprocessing.gsa_versioning publish \
    --candidate "$PIPELINE_OUTPUT_DIR" --release "$PROCESSED_DIR" \
    --archive-root "${ARCHIVE_ROOT:-data/processed/gsa_releases}" \
    ${ALLOW_REPROCESS:+--allow-reprocess})
  PUBLISH_STATUS=$?
  set -e
  echo "$PUBLISH_OUT"
  if [ "$PUBLISH_STATUS" -eq 3 ]; then
    echo "== no change: the validated release in $PROCESSED_DIR stays active; nothing was replaced"
    exit 0
  fi
  if [ "$PUBLISH_STATUS" -ne 0 ]; then
    echo "== release refused; the current release in $PROCESSED_DIR is unchanged"
    exit 1
  fi
  ARCHIVED=$(printf '%s\n' "$PUBLISH_OUT" | sed -n 's/^archived=//p')
  # the previous release is archived and verified: replace it in the release folder
  find "$PROCESSED_DIR" -mindepth 1 -maxdepth 1 -type f ! -name .gitkeep -delete
  for f in "${RELEASE_FILES[@]}"; do
    cp -p "$PIPELINE_OUTPUT_DIR/$f" "$PROCESSED_DIR/"
  done
fi
ls -l "$PROCESSED_DIR"

echo "== coverage: dictionary vs src/schema/output_record.py, and every record"
python -m src.preprocessing.check_dictionary_coverage --require-records

echo "== manifest"
python -m src.preprocessing.processed_manifest build

echo "== release note"
COMMIT=$(git rev-parse --short HEAD)
{
  echo "Team Aurora - Global Solar Atlas output records (ADR 0002 schema), Sprint 2 processed release"
  echo "Packaged $(date -u +'%Y-%m-%d %H:%M UTC') from repository commit $COMMIT (task 01A-79)."
  python - <<'PY'
import json
m = json.load(open("docs/provenance/processed_manifest.json"))
p = m.get("producer") or {}
if p:
    print(f"Produced by {p.get('pipeline_script')} (sha256 {p.get('pipeline_script_sha256')})"
          + (f", commit {p['producer_commit']}" if p.get("producer_commit") else "")
          + f", run {p.get('generated_at')}; {p.get('record_count')} records; "
          + f"dataset_version {p.get('dataset_version')}.")
PY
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

echo "== release history (01A-93)"
python -m src.preprocessing.gsa_versioning record --release "$PROCESSED_DIR" \
  ${ARCHIVED:+--archived "$ARCHIVED"}

echo "== verified. Review docs/provenance/processed_manifest.json and .md and"
echo "   docs/provenance/gsa_release_history.json before committing."
if [ -n "$ARCHIVED" ]; then
  echo "   The previous release is kept in $ARCHIVED; copy that folder to SharePoint"
  echo "   Data > global-solar-atlas > processed > gsa_releases/ before replacing the shared copy."
fi
echo "   Then copy $PROCESSED_DIR (all six files) to SharePoint Data > global-solar-atlas > processed/"
echo "   and verify that separate copy against the committed manifest:"
echo "   PROCESSED_DIR=<copy> python -m src.preprocessing.processed_manifest verify"
