# Global Solar Atlas Data Provenance and Governance Record

## 1. Purpose

This document records the provenance, governance, licensing, selected data layers, units, spatial and temporal characteristics, storage approach, acquisition and re-pull procedure, processing lineage, and traceability information for the Global Solar Atlas (GSA) dataset used by Team Aurora in the ClimateGPT Model Context Protocol (MCP) Data Integration project.

The purpose of this record is to ensure that the Global Solar Atlas data used by the project is traceable, reproducible, appropriately documented, and suitable for downstream processing and MCP-based data access.

This record reflects the Global Solar Atlas data package prepared for Team Aurora during Sprint 2 and should be updated if the selected layers, processing workflow, storage environment, or project requirements change.

---

## 2. Data Provider and Source

- **Dataset:** Global Solar Atlas (GSA)
- **Provider:** World Bank Group / Energy Sector Management Assistance Program (ESMAP)
- **Data provider / developer:** Solargis
- **Dataset/model version:** v2.2.68
- **Source package file date:** 2026-05-06
- **Dataset period:** Ending 2025
- **License:** Creative Commons Attribution 4.0 (CC BY 4.0), subject to the mandatory additional terms stated in the Global Solar Atlas Terms of Use.
- **Attribution:** Data obtained from the “Global Solar Atlas 2.0”, a free, web-based application developed and operated by Solargis s.r.o. on behalf of the World Bank Group, utilizing Solargis data, with funding provided by the Energy Sector Management Assistance Program (ESMAP).
- **Project use:** Solar-resource data source for the ClimateGPT MCP integration
- **Team data package prepared:** 15 September 2026
  
- Raw GSA source package staged in team storage: 17 September 2026
- Raw source package: 9 original GeoTIFF ZIP files
- Raw source package size: 18,273,142,634 bytes (approximately 18.27 GB)
- Agreed raw-data storage location: Team site > Files > Data > global-solar-atlas > raw

The Global Solar Atlas provides geospatial solar-resource and photovoltaic power-potential information that can be used to evaluate solar-energy conditions at locations covered by the dataset.

For Team Aurora, the original Global Solar Atlas downloads are treated as the source-of-record data. Processed CSV and Parquet products are derived from these source files for analysis and eventual MCP-based access.

---

## 3. Selected Data Layers

The Global Solar Atlas source package used by Team Aurora contains the following solar-resource and supporting layers:

| Layer | Description |
|---|---|
| PVOUT | Photovoltaic power potential |
| Monthly PVOUT climatology | Monthly photovoltaic power potential (`pvout_m01` through `pvout_m12`) |
| GHI | Global Horizontal Irradiation |
| DNI | Direct Normal Irradiation |
| DIF | Diffuse Horizontal Irradiation |
| GTI | Global Irradiation at Optimum Tilt |
| OPTA | Optimum PV Panel Tilt |
| TEMP | Air Temperature |
| ELE | Elevation |

For the initial Sprint 2 implementation, **PVOUT is being treated as the working primary layer**, pending final confirmation by Team Aurora and the project partners.

The other selected source layers remain available within the Team Aurora data package and may be incorporated where required by approved project use cases, MCP tools, or downstream analyses.

---

## 4. PVOUT Layer

PVOUT (Photovoltaic Power Output / photovoltaic power potential) represents modeled photovoltaic electricity-generation potential for a location.

For the Team Aurora Global Solar Atlas package, the `pvout` field represents the **long-term annual-average PV power potential**, expressed in:

**kWh/kWp per day**

The annual figure presented by the Global Solar Atlas website can be obtained by multiplying the daily long-term average by approximately 365.

The processed dataset also contains monthly climatological PVOUT fields:

`pvout_m01` through `pvout_m12`

These represent long-term monthly-average PV power potential for January through December.

The PVOUT values should not be interpreted as real-time electricity generation, measured plant production, or a daily historical time series. They represent modeled long-term climatological solar-energy potential.

PVOUT is therefore suitable for location-based comparisons and solar-resource assessment use cases, provided the units and climatological interpretation are retained in MCP responses.

---

## 5. Spatial and Temporal Characteristics

The Global Solar Atlas data used in the Team Aurora package is geospatial raster data derived from GeoTIFF source products.

For the Team Aurora processed implementation:

- **Coordinate reference:** WGS84
- **Processed grid:** Approximately 1 km
- **Processed grid spacing:** Approximately 30 arc-seconds
- **Latitude/longitude:** Cell-center coordinates
- **Geographic coverage:** Global, subject to source-data coverage
- **Primary PVOUT temporal meaning:** Long-term annual average
- **Monthly PVOUT temporal meaning:** Long-term monthly climatology
- **Real-time data:** No
- **Daily historical time series:** No

The original GSA source layers do not all have the same native spatial resolution. GHI, DNI, DIF, and GTI are provided at approximately 9 arc-seconds (~250 m), while PVOUT, OPTA, TEMP, and ELE are provided at approximately 30 arc-seconds (~1 km). The Team Aurora processed representation uses an approximately 1-km working grid; therefore, the processed resolution should not be interpreted as the native resolution of every source layer.

The package documentation notes that the values are long-term modeled averages rather than daily or yearly observational time-series records.

The processed 1-km representation is the working representation prepared for Team Aurora. Source-specific spatial characteristics should continue to be preserved in provenance documentation where they differ from the processed representation.

---

## 6. Column Definitions and Units

The Team Aurora processed Global Solar Atlas dataset uses the following principal fields.

| Column | Meaning | Unit |
|---|---|---|
| `lat` | Latitude of processed grid-cell center | degrees |
| `lon` | Longitude of processed grid-cell center | degrees |
| `pvout` | Long-term annual-average PV power potential | kWh/kWp per day |
| `pvout_m01`–`pvout_m12` | Long-term monthly-average PV power potential, January–December | kWh/kWp per day |
| `ghi` | Global Horizontal Irradiation | kWh/m² per day |
| `dni` | Direct Normal Irradiation | kWh/m² per day |
| `dif` | Diffuse Horizontal Irradiation | kWh/m² per day |
| `gti` | Global Irradiation at Optimum Tilt | kWh/m² per day |
| `opta` | Optimum PV panel tilt | degrees |
| `temp` | Long-term average air temperature at approximately 2 m | °C |
| `ele` | Elevation | m |
| `source` | Data-source provenance field | text |
| `version` | Dataset/version provenance field | text |
| `layer_date` | Source-layer date/provenance field | text |

Units and temporal meanings must be retained when the dataset is exposed through MCP so that returned values can be interpreted correctly.

---

## 7. Source Files and Raw Data Package

The Team Aurora data package was generated from nine original Global Solar Atlas downloads.

The source package contains data associated with:

1. DIF
2. DNI
3. ELE
4. GHI
5. GTI
6. OPTA
7. PVOUT
8. Monthly PVOUT
9. TEMP

The provider download/source manifest is recorded in:
world_manifest.json

The staged team package is additionally documented by docs/provenance/gsa_manifest.md and docs/provenance/gsa_manifest.json, which record the staged filenames, file sizes, SHA-256 checksums, and retrieval information.

The nine original downloaded GeoTIFF ZIP files total 18,273,142,634 bytes (approximately 18.27 GB).

The original GeoTIFF ZIP files are retained as the source of record and are not intended to be committed directly to the GitHub repository.

A SHA-256 checksum is recorded for each of the nine original source ZIP files in:

`SHA256SUMS_raw_zips.txt`

These checksums allow the team to verify that a downloaded source file matches the version used to create the Sprint 2 processed data package.

### Independent Source-File Integrity Check

As an additional integrity check, the OPTA source archive was independently verified against the SHA-256 checksum recorded for the source package.

- **File:** `World_OPTA_GISdata_LTAy_GlobalSolarAtlas-v2_GEOTIFF.zip`
- **Expected SHA-256:** `06f4f474574dc4ac49b331c7ffecb4b169c9e1f4fa1a51443c7a44a8b1ce8af8`
- **Calculated SHA-256:** `06f4f474574dc4ac49b331c7ffecb4b169c9e1f4fa1a51443c7a44a8b1ce8af8`
- **Verification result:** PASS

The independently calculated checksum matched the checksum recorded for the OPTA source archive. This confirms that the OPTA ZIP used for the Team Aurora data package is byte-for-byte consistent with the corresponding recorded source-file checksum.

The remaining source archives are governed through the package checksum manifest and shared raw-data storage. This independent OPTA verification serves as a reproducibility and integrity spot-check and should not be interpreted as an independent verification of every source archive by the author of this record.

The original source archives are maintained in the Team Aurora shared project storage rather than in the GitHub repository because of their large file sizes.

---

## 8. Processed Data Products

The Team Aurora Global Solar Atlas workflow includes project-friendly processed representations derived from the raw GeoTIFF source data.

The processing workflow reads the source raster data in manageable windows/chunks and produces processed tabular outputs.

The package contains:

### CSV extracts

The `extracts/` directory contains smaller plain CSV files intended for quick inspection and exploratory analysis.

Documented extracts include:

- `gsa_pilot_places_all_layers.csv`  
  Contains selected pilot locations with all available layers using the nearest processed 1-km grid cell.

- `gsa_virginia_1km.csv`  
  Contains the processed Virginia 1-km grid within the documented bounding area.

- `gsa_world_10km.csv`  
  Contains a global grid thinned to approximately every tenth processed cell, or approximately 10 km, for lighter-weight global exploration.

- `gsa_column_summary.csv`  
  Contains summary statistics and null-share information for columns in the processed dataset.

### Parquet data

The processing design includes a larger partitioned Parquet representation of the approximately 1-km working grid.

The planned Parquet representation is partitioned by latitude band so that data can be queried selectively rather than loading the entire global dataset into memory.

The documented expected size for this processed Parquet representation is approximately 10 GB.

These processed representations are more appropriate than the raw GeoTIFF files for tabular querying, exploratory analysis, and development of MCP-based data-access functionality.

---

## 9. Data Acquisition and Re-Pull Procedure

The Global Solar Atlas raw data should be acquired from the original provider and preserved unchanged in the agreed Team Aurora raw-data storage location.

For Sprint 2, the agreed raw-data location is:

`Team site > Files > Data > global-solar-atlas > raw`

The acquisition workflow established in task 01A-60 uses:

`src/preprocessing/acquire_gsa.py`

The workflow supports acquisition of the selected Global Solar Atlas source layers and records the source-file information required for reproducibility. The staged package is documented through the committed manifests under `docs/provenance/`, including filenames, file sizes, SHA-256 checksums, and retrieval information.

The current Global Solar Atlas values are long-term modelled averages rather than a regularly updating observational time series. Therefore, there is no daily or monthly-by-year refresh schedule for this package. The provider republishes the dataset when the underlying model changes.

For a future re-pull, the team should:

1. Check the Global Solar Atlas provider for a newer dataset/model release.
2. Run the documented acquisition workflow for the required layer or layers.
3. Preserve the newly acquired raw source files unchanged in the agreed team storage.
4. Regenerate the manifest and SHA-256 checksums.
5. Compare the new provider release information, file sizes, and checksums with the previously recorded package.
6. Re-run downstream preprocessing and validation where the source data has changed.
7. Update the provenance record with the new model version, release date, retrieval date, and resulting processed-data information.

The current staged package corresponds to Global Solar Atlas model v2.2.68, released in May 2026, with the represented dataset period ending in 2025.

## 10. Processing Lineage

The current and planned Global Solar Atlas data lineage for Team Aurora can be represented as:

```text
Global Solar Atlas
        ↓
Provider source / download
        ↓
src/preprocessing/acquire_gsa.py
        ↓
Nine original GeoTIFF ZIP files
        ↓
Team raw-data storage
        ↓
Manifest + SHA-256 integrity verification
        ↓
Raster preprocessing / processed representations
        ↓
CSV extracts + partitioned Parquet dataset
        ↓
[Planned downstream integration]
        ↓
Project data-access layer
        ↓
MCP server / MCP tools
        ↓
ClimateGPT / MCP client
        ↓
Structured response with provenance

```

This lineage should be maintained throughout the project so that, once MCP-based data access is implemented, returned values can be traced through the processed representation to the corresponding Global Solar Atlas source data.

---

## 11. Official References

The provider, dataset version, selected layers, units, spatial characteristics, temporal interpretation, licensing, and attribution requirements documented in this record were verified against the official Global Solar Atlas documentation and the metadata distributed with the downloaded source package.

Official Global Solar Atlas references:

- Global Solar Atlas: https://globalsolaratlas.info/
- Global Solar Atlas FAQ and technical documentation: https://globalsolaratlas.info/support/faq
- Global Solar Atlas Terms of Use: https://globalsolaratlas.info/support/terms-of-use

Package-specific version, release-date, represented-period, file-size, and checksum information in this record is based on the source files and manifests retained by Team Aurora for the staged Global Solar Atlas package.
