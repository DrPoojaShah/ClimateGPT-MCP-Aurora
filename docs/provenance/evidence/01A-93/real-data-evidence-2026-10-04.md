# 01A-93 evidence on the real data (2026-10-04)

Branch `01A-93-gsa-versioning` from `main` at `091eec1`; code commit `985db85`. Source archive `World_PVOUT_GISdata_LTAy_AvgDailyTotals_GlobalSolarAtlas-v2_GEOTIFF.zip`, SHA-256 `97a206a0ba78ce4d0b08cb640003d0bc5c6066ffc79c63a5dd335bc3ec4852eb`.

Each step below is the command that was run, its exit code and its output (Colab, Python 3.13.15).

## E1 live update check

`python -m src.preprocessing.gsa_versioning check --json-out docs/provenance/evidence/01A-93/update-check-2026-10-04.json` (exit 0)

```
validated release: v2.2.68 (raw manifest docs/provenance/gsa_manifest.json)
provider list: https://api.globalsolaratlas.info/download/World
  unchanged            PVOUT_LTAy  World_PVOUT_GISdata_LTAy_AvgDailyTotals_GlobalSolarAtlas-v2_GEOTIFF.zip 
  unchanged            PVOUT_LTAm  World_PVOUT_GISdata_LTAm_AvgDailyTotals_GlobalSolarAtlas-v2_GEOTIFF.zip 
  unchanged            GHI         World_GHI_GISdata_LTAy_AvgDailyTotals_GlobalSolarAtlas-v2_GEOTIFF.zip 
  unchanged            DNI         World_DNI_GISdata_LTAy_AvgDailyTotals_GlobalSolarAtlas-v2_GEOTIFF.zip 
  unchanged            DIF         World_DIF_GISdata_LTAy_AvgDailyTotals_GlobalSolarAtlas-v2_GEOTIFF.zip 
  unchanged            GTI         World_GTI_GISdata_LTAy_AvgDailyTotals_GlobalSolarAtlas-v2_GEOTIFF.zip 
  unchanged            OPTA        World_OPTA_GISdata_LTAy_GlobalSolarAtlas-v2_GEOTIFF.zip 
  unchanged            TEMP        World_TEMP_GISdata_LTAy_GlobalSolarAtlas-v2_GEOTIFF.zip 
  unchanged            ELE         World_ELE_GISdata_GlobalSolarAtlas-v2_GEOTIFF.zip 
report written: docs/provenance/evidence/01A-93/update-check-2026-10-04.json
NO CHANGE: the provider files match the validated release; nothing is downloaded and the current release stays active.
```

## E2a pipeline on the validated archive

`python -m src.preprocessing.raster_pipeline` (exit 0)

```
Wrote 27 validated records
JSON: /content/aurora/data/processed/gsa_pvout_records.json
CSV : /content/aurora/data/processed/gsa_pvout_records.csv
Metadata: /content/aurora/data/processed/gsa_pvout_records.metadata.json
GeoJSON : /content/aurora/data/processed/gsa_pvout_records.geojson
Run     : /content/aurora/data/processed/gsa_pvout_records.run.json
```

## E2b package the release

`bash scripts/release_processed.sh` (exit 0)

```
== staging the release in data/processed/gsa
== versioning: compare the new output with the current release (01A-93)
candidate: gsa-v2.2.68-2026-05-06 (2026-10-04T18:53:37.672700+00:00)
FIRST RELEASE in data/processed/gsa: nothing to archive
total 120
-rw-r--r-- 1 root root 12450 Oct  4 18:53 gsa_pvout_records.csv
-rw-r--r-- 1 root root 49241 Oct  4 18:53 gsa_pvout_records.geojson
-rw-r--r-- 1 root root 41655 Oct  4 18:53 gsa_pvout_records.json
-rw-r--r-- 1 root root   725 Oct  4 18:53 gsa_pvout_records.metadata.json
-rw-r--r-- 1 root root  1791 Oct  4 18:53 gsa_pvout_records.run.json
== coverage: dictionary vs src/schema/output_record.py, and every record
schema fields: 43; documented fields: 43
dictionary matches the schema
== manifest
manifest written: 5 files, 105,862 bytes -> /content/aurora/docs/provenance/processed_manifest.md
== release note
Team Aurora - Global Solar Atlas output records (ADR 0002 schema), Sprint 2 processed release
Packaged 2026-10-04 18:53 UTC from repository commit 985db85 (task 01A-79).
Produced by src/preprocessing/raster_pipeline.py (sha256 29fba1014270d217a980df7a1f0005701a73e6f2fab57f7feacbfeaf2984156a), commit 36956ff, run 2026-10-04T18:53:37.672700+00:00; 27 records; dataset_version gsa-v2.2.68-2026-05-06.
Files, sizes, row counts and SHA-256 sums: docs/provenance/processed_manifest.md in the repository.
Record schema: docs/adr/0002-generic-output-schema.md and src/schema/output_record.py.
Field definitions and reading rules: docs/data_dictionary/ in the repository.
Limitations: docs/limitations/gsa_pvout_limitations.md.

Attribution (required with any value shown to a user):
Obtained from the Global Solar Atlas 2.0, a free, web-based application developed and operated by Solargis s.r.o. on behalf of the World Bank Group, utilizing Solargis data, with funding provided by the Energy Sector Management Assistance Program (ESMAP).

Row counts:
  gsa_pvout_records.csv: 27 rows, 12,450 bytes
  gsa_pvout_records.geojson: 27 rows, 49,241 bytes
  gsa_pvout_records.json: 27 rows, 41,655 bytes
  gsa_pvout_records.metadata.json: n/a rows, 725 bytes
  gsa_pvout_records.run.json: n/a rows, 1,791 bytes
== manifest again, so README.txt is covered too
manifest written: 6 files, 107,161 bytes -> /content/aurora/docs/provenance/processed_manifest.md
== verify the folder against the manifest
PASS     README.txt
PASS     gsa_pvout_records.csv
PASS     gsa_pvout_records.geojson
PASS     gsa_pvout_records.json
PASS     gsa_pvout_records.metadata.json
PASS     gsa_pvout_records.run.json
ALL PASS
== release history (01A-93)
history: gsa-v2.2.68-2026-05-06 recorded in docs/provenance/gsa_release_history.json
== verified. Review docs/provenance/processed_manifest.json and .md and
   docs/provenance/gsa_release_history.json before committing.
   Then copy data/processed/gsa (all six files) to SharePoint Data > global-solar-atlas > processed/
   and verify that separate copy against the committed manifest:
   PROCESSED_DIR=<copy> python -m src.preprocessing.processed_manifest verify
```

## E3a pipeline again on the same archive

`python -m src.preprocessing.raster_pipeline` (exit 0)

```
Wrote 27 validated records
JSON: /content/aurora/data/processed/gsa_pvout_records.json
CSV : /content/aurora/data/processed/gsa_pvout_records.csv
Metadata: /content/aurora/data/processed/gsa_pvout_records.metadata.json
GeoJSON : /content/aurora/data/processed/gsa_pvout_records.geojson
Run     : /content/aurora/data/processed/gsa_pvout_records.run.json
```

## E3b package again

`bash scripts/release_processed.sh` (exit 0)

```
== staging the release in data/processed/gsa
== versioning: compare the new output with the current release (01A-93)
candidate: gsa-v2.2.68-2026-05-06 (2026-10-04T18:53:42.568846+00:00)
current:   gsa-v2.2.68-2026-05-06 (2026-10-04T18:53:37.672700+00:00)
NO CHANGE: the candidate records are identical to the current release; nothing was replaced
== no change: the validated release in data/processed/gsa stays active; nothing was replaced
```

## E4 same dataset_version, changed records

`bash scripts/release_processed.sh` (exit 1)

```
== staging the release in data/processed/gsa
== versioning: compare the new output with the current release (01A-93)
ERROR: REFUSED: same dataset_version but different record files. A source change must come with a new dataset_version; a pipeline fix needs --allow-reprocess so the current release is archived first
== release refused; the current release in data/processed/gsa is unchanged
```

## E5 simulated new release (separate folder)

`python -m src.preprocessing.gsa_versioning --manifest /content/sim/simulated_gsa_manifest.json publish --candidate /content/sim/candidate --release /content/sim/release --archive-root /content/sim/archive` (exit 0)

```
candidate: gsa-v2.3.0-2027-01-15 (2026-10-04T18:53:42.568846+00:00)
current:   gsa-v2.2.68-2026-05-06 (2026-10-04T18:53:37.672700+00:00)
ARCHIVED the current release to /content/sim/archive/gsa-v2.2.68-2026-05-06 (verified)
archived=/content/sim/archive/gsa-v2.2.68-2026-05-06
```

## E6 trace gsa:PVOUT:fairfax-va-gmu

`python -m src.preprocessing.gsa_versioning trace gsa:PVOUT:fairfax-va-gmu` (exit 0)

```
PASS  record                         gsa:PVOUT:fairfax-va-gmu = 4.010000228881836 kWh/kWp/day (available)
PASS  dataset_version                gsa-v2.2.68-2026-05-06
PASS  records file sha256            6c5c2593fdce552da69cca278063da73bce906f64a093a40ff156a673976f03b
PASS  committed processed manifest   docs/provenance/processed_manifest.json
PASS  pipeline run                   src/preprocessing/raster_pipeline.py sha256 29fba1014270d217... at 2026-10-04T18:53:37.672700+00:00
PASS  source archive sha256          97a206a0ba78ce4d0b08cb640003d0bc5c6066ffc79c63a5dd335bc3ec4852eb
PASS  raw manifest entry             PVOUT_LTAy: World_PVOUT_GISdata_LTAy_AvgDailyTotals_GlobalSolarAtlas-v2_GEOTIFF.zip, 361,720,317 bytes
PASS  provider release               v2.2.68, file date 2026-05-06, https://api.globalsolaratlas.info/download/World/World_PVOUT_GISdata_LTAy_AvgDailyTotals_GlobalSolarAtlas-v2_GEOTIFF.zip
TRACE OK
```

## E6 trace gsa:PVOUT:reykjavik-iceland

`python -m src.preprocessing.gsa_versioning trace gsa:PVOUT:reykjavik-iceland` (exit 0)

```
PASS  record                         gsa:PVOUT:reykjavik-iceland = None kWh/kWp/day (unavailable)
PASS  dataset_version                gsa-v2.2.68-2026-05-06
PASS  records file sha256            6c5c2593fdce552da69cca278063da73bce906f64a093a40ff156a673976f03b
PASS  committed processed manifest   docs/provenance/processed_manifest.json
PASS  pipeline run                   src/preprocessing/raster_pipeline.py sha256 29fba1014270d217... at 2026-10-04T18:53:37.672700+00:00
PASS  source archive sha256          97a206a0ba78ce4d0b08cb640003d0bc5c6066ffc79c63a5dd335bc3ec4852eb
PASS  raw manifest entry             PVOUT_LTAy: World_PVOUT_GISdata_LTAy_AvgDailyTotals_GlobalSolarAtlas-v2_GEOTIFF.zip, 361,720,317 bytes
PASS  provider release               v2.2.68, file date 2026-05-06, https://api.globalsolaratlas.info/download/World/World_PVOUT_GISdata_LTAy_AvgDailyTotals_GlobalSolarAtlas-v2_GEOTIFF.zip
TRACE OK
```

## E6 trace gsa:PVOUT:virginia-bbox:mean

`python -m src.preprocessing.gsa_versioning trace gsa:PVOUT:virginia-bbox:mean` (exit 0)

```
PASS  record                         gsa:PVOUT:virginia-bbox:mean = 3.927606536281169 kWh/kWp/day (available)
PASS  dataset_version                gsa-v2.2.68-2026-05-06
PASS  records file sha256            6c5c2593fdce552da69cca278063da73bce906f64a093a40ff156a673976f03b
PASS  committed processed manifest   docs/provenance/processed_manifest.json
PASS  pipeline run                   src/preprocessing/raster_pipeline.py sha256 29fba1014270d217... at 2026-10-04T18:53:37.672700+00:00
PASS  source archive sha256          97a206a0ba78ce4d0b08cb640003d0bc5c6066ffc79c63a5dd335bc3ec4852eb
PASS  raw manifest entry             PVOUT_LTAy: World_PVOUT_GISdata_LTAy_AvgDailyTotals_GlobalSolarAtlas-v2_GEOTIFF.zip, 361,720,317 bytes
PASS  provider release               v2.2.68, file date 2026-05-06, https://api.globalsolaratlas.info/download/World/World_PVOUT_GISdata_LTAy_AvgDailyTotals_GlobalSolarAtlas-v2_GEOTIFF.zip
TRACE OK
```

## E7 status

`python -m src.preprocessing.gsa_versioning status` (exit 0)

```
current release: gsa-v2.2.68-2026-05-06, 27 records, run 2026-10-04T18:53:37.672700+00:00 (data/processed/gsa)
archived releases: none
history: gsa-v2.2.68-2026-05-06 packaged 2026-10-04T18:53:38Z from World_PVOUT_GISdata_LTAy_AvgDailyTotals_GlobalSolarAtlas-v2_GEOTIFF.zip (file date 2026-05-06)
```
