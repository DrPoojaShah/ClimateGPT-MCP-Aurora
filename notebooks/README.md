# Notebooks

Exploratory and validation notebooks for the Global Solar Atlas (GSA) and NASA POWER data. Raw data and large processed outputs are not committed; only the small reference tables in `data/processed/` (pilot places, pilot PVOUT values and their API check, place areas and name clashes) are. Each notebook says which inputs it reads.

Setup (Python 3.12, on top of the main environment):

```bash
pip install -r requirements.txt -r requirements-analysis.txt
```

| Notebook | Task | What it shows | Inputs |
|---|---|---|---|
| `01_gsa_source_inspection.ipynb` | 01A-62 | Structure of the raw GSA PVOUT GeoTIFFs: size, CRS, bounds, resolution, data type, NoData | Extracted GeoTIFFs in `yearly/` and `monthly/` next to the notebook. The stored outputs are from the original inspection run, which executed only the first cells in order; re-run top to bottom to regenerate them |
| `01A-65_gsa_descriptive_stats.ipynb` | 01A-65 | Descriptive statistics and missingness of GSA PVOUT | GSA provider ZIP in `data/raw/gsa/` (`python -m src.preprocessing.acquire_gsa download --layer PVOUT_LTAy`) |
| `02_gsa_eda.ipynb` | 01A-66 | Spatial and seasonal EDA: Virginia PV potential at 1 km, seasonal swing at the 26 pilot places, coverage edges and NoData behaviour, global DNI share | Team GSA data package (below) |
| `03_gsa_eda_partner_questions.ipynb` | 01A-66 | Four partner-driven test questions: Fairfax cell vs county, state and US; winter floor at the pilot cities; DC metro heat-map GeoJSON; Reykjavik and Fairbanks coverage guardrail | Team GSA data package (below) |
| `03_gsa_quality_validation.ipynb` | 01A-78 | Independent validation of the 01A-77 pipeline output against raw raster reads | GSA provider ZIP in `data/raw/gsa/` and the pipeline output |
| `01A-71_gsa_nasa_power_comparison.ipynb` | 01A-71 | GSA PVOUT vs NASA POWER irradiance at the 26 pilot places (different measures, compared side by side, never mixed) | `docs/limitations/evidence/pilot-places.csv`, `docs/limitations/evidence/native-pilot-samples.csv` and the public NASA POWER API |
| `01A_100_nasa_power_eda.ipynb` | 01A-100 | NASA POWER exploration, profiling and parameter selection; analysis only | `data/processed/pilot_locations.csv`, `docs/limitations/evidence/native-pilot-samples.csv` and the public NASA POWER API; writes `docs/eda/nasa_power/` |

**Team GSA data package.** `02_gsa_eda.ipynb` and `03_gsa_eda_partner_questions.ipynb` read the shared package at Team site > Files > Data > global-solar-atlas (sync it with OneDrive first, or set `GSA_DATA` to the local path of that folder) through `extracts/gsa_loader.py` in that package. Their figure folders (`fig/`, `fig2/`) are generated and not committed; the PDF write-up with all figures is on the team site (01A-66).
