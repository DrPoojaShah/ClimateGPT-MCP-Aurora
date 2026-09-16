# Global Solar Atlas Data Provenance and Governance Record

## 1. Purpose

This document records the provenance, governance, licensing, selected data layers, units, climatological meaning, storage approach, and data re-acquisition procedure for the Global Solar Atlas (GSA) dataset used by Team Aurora in the ClimateGPT MCP Data Integration project.

The purpose of this record is to ensure that the dataset used by the project is traceable, reproducible, and appropriately documented for downstream processing and MCP-based data access.

## 2. Data Provider and Source

- **Dataset:** Global Solar Atlas (GSA)
- **Provider:** World Bank Group / ESMAP
- **Data source:** Global Solar Atlas
- **Dataset version:** 2.2.68
- **Licence:** Creative Commons Attribution 4.0 International (CC BY 4.0)
- **Project use:** Solar-resource data source for the ClimateGPT MCP integration

The Global Solar Atlas provides geospatial solar-resource information that can be used to evaluate solar-energy potential at locations covered by the dataset.

## 3. Selected Data Layers

Global Solar Atlas provides several solar-resource and supporting layers, including:

- Global Horizontal Irradiation (GHI)
- Direct Normal Irradiation (DNI)
- Global Tilted Irradiation (GTI)
- Photovoltaic Power Output (PVOUT)
- Optimum Tilt Angle (OPTA)
- Air Temperature (TEMP)
- Elevation (ELE)

For the initial Sprint 2 implementation, **PVOUT is currently being treated as the working primary layer, pending final team confirmation**.

Additional GSA layers may be incorporated where required by the approved project use cases and MCP data-access requirements.

## 4. PVOUT Layer

**PVOUT (Photovoltaic Power Output)** represents the estimated electricity production potential of a photovoltaic power system based on the solar resource and associated modelling assumptions.

The GSA data represents climatological or long-term-average conditions rather than real-time or daily observations. Therefore, the dataset should not be interpreted as current weather conditions or short-term solar forecasts.

The exact unit, spatial resolution, temporal interpretation, and relevant modelling assumptions used for the selected PVOUT files will be verified against the Global Solar Atlas documentation and the downloaded source files before this record is finalized.

## 5. Spatial and Temporal Characteristics

The Global Solar Atlas distributes geospatial raster data, including GeoTIFF products, that support location-based solar-resource analysis.

For the Team Aurora implementation:

- Source data format: GeoTIFF
- Geographic coverage: Global
- Initial project layer: PVOUT
- Spatial resolution: To be verified from the selected source file and GSA documentation
- Temporal meaning: Climatological / long-term average
- Real-time data: No

These characteristics will be preserved in the project metadata so that downstream MCP consumers can correctly interpret returned values.

## 6. Licence and Attribution

The Global Solar Atlas data used by the project is provided under the **Creative Commons Attribution 4.0 International (CC BY 4.0)** licence.

Appropriate attribution to the Global Solar Atlas, World Bank Group, and ESMAP will be maintained in project documentation and downstream use of the data.

The final attribution wording will be recorded according to the attribution guidance supplied with the Global Solar Atlas dataset.

## 7. Data Storage and Repository Governance

Raw Global Solar Atlas downloads should not be committed directly to the GitHub repository.

The repository documentation indicates that raw downloads are excluded from version control. Project code, metadata, documentation, and reproducible acquisition/processing instructions may be maintained in GitHub while large source-data files are stored separately.

The final shared storage location for the Global Solar Atlas source data will be recorded once confirmed by the team.

- **Raw data storage location:** Pending team confirmation
- **Total source-data size:** Pending verification
- **GitHub storage:** Raw source data not committed
- **Processed/sample data:** Stored only where consistent with repository size and governance requirements

## 8. Data Acquisition and Re-Pull Procedure

The Global Solar Atlas data can be re-acquired from the original provider rather than relying on a manually maintained copy.

Team Aurora currently has acquisition and processing scripts prepared for the Global Solar Atlas workflow. These scripts support downloading and processing the source data for project use.

The reproducible re-pull procedure will document:

1. the authoritative Global Solar Atlas source;
2. the selected layer(s);
3. the acquisition script or download procedure;
4. the source file format;
5. the processing/conversion procedure where applicable; and
6. the resulting project-ready data artefacts.

The exact command and storage path will be added after the team confirms the Sprint 2 storage environment and execution workflow.

## 9. Refresh and Version Management

Global Solar Atlas is being treated as a reference/climatological dataset rather than a continuously updated real-time data feed.

Dataset version, source-file dates, and relevant acquisition dates will be recorded so that the project can identify which GSA release was used.

If the upstream dataset changes, the team should re-run the documented acquisition and processing procedure and verify that schema, units, spatial characteristics, and metadata remain compatible with the MCP integration.

## 10. Provenance Traceability

The following provenance information will be maintained for the selected GSA data:

- Provider and authoritative source
- Dataset/version information
- Selected layer(s)
- Source-file dates
- Units
- Spatial resolution
- Temporal/climatological meaning
- Geographic coverage
- Licence and attribution
- Storage location
- Acquisition/re-pull procedure
- Processing steps
- Refresh/version information

This information provides traceability from the original Global Solar Atlas source through Team Aurora's processing workflow and eventual MCP-accessible outputs.

## 11. Open Items

The following items require confirmation before this provenance record is considered final:

- Final confirmation that PVOUT is the initial Sprint 2 layer
- Exact PVOUT unit from the selected GSA product
- Exact spatial resolution of the selected PVOUT source file
- Source/download file dates
- Total downloaded data size
- Final shared raw-data storage location
- Final re-pull command/procedure
- Official attribution wording
- Refresh/update information from GSA documentation

These items will be updated as the Sprint 2 data foundation and deployment environment are finalized.
