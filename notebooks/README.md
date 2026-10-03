# Notebooks

Exploratory and validation notebooks for the Global Solar Atlas (GSA) data package. They read the shared package at Team site > Files > Data > global-solar-atlas (sync it with OneDrive first, or set `GSA_DATA` to the local path of that folder) through `extracts/gsa_loader.py`. Raw and processed data are never committed to this repository.

Setup: `pip install duckdb pandas matplotlib`

| Notebook | Card | Purpose |
|---|---|---|
| `02_gsa_eda.ipynb` | 01A-66 | Spatial and seasonal EDA: Virginia PV potential at 1 km, seasonal swing at the 26 pilot places, coverage edges and NoData behaviour, global DNI share. Seven figures written to `fig/`. |
| `03_gsa_eda_partner_questions.ipynb` | 01A-66 | Answers four partner-driven test questions (Fairfax cell vs county/state/US, winter floor at the pilot cities, DC metro heat-map GeoJSON with metadata, Reykjavik and Fairbanks coverage guardrail). Figures written to `fig2/`. |

Figure output folders (`fig/`, `fig2/`) are generated and not committed; the PDF write-up with all figures is on the team site under DRAFTS > JOHN MATTHEW KOPE > 01A-66.
- `01A_100_nasa_power_eda.ipynb` - NASA POWER exploration, profiling and GSA comparison (task 01A-100); analysis only, outputs in `docs/eda/nasa_power/`. `01A_100_publish.ipynb` executes it inside a clone and commits the results.
