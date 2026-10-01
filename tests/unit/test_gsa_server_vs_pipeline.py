"""Compare the merged 01A-81 server records with the 01A-77 pipeline snapshot.

The snapshot is the actual producer output (commit 36956ff) validated under
01A-78. Since the 01A-83 rewiring the server serves that release directly, so
every field (data and labels) must agree and the area statistic must be served.
The former strict xfails for the four label gaps and the missing area tool were
removed when the server was changed; they must never be re-added as skips.
"""

import json
import math
from pathlib import Path

import pytest

from src.mcp.gsa_pilot_data import (
    get_area_statistic_record,
    get_pilot_pvout_record,
    list_pilot_places,
)

SNAPSHOT = json.loads(
    (
        Path(__file__).parents[1] / "fixtures/mcp/gsa_pvout_records_snapshot.json"
    ).read_text()
)["records"]
POINTS = {
    (r["query_lat"], r["query_lon"]): r
    for r in SNAPSHOT
    if r["record_kind"] == "point_value"
}
AREAS = [r for r in SNAPSHOT if r["record_kind"] == "area_statistic"]
PLACES = list_pilot_places()

DATA_FIELDS = (
    "value",
    "status",
    "reason",
    "unit",
    "source_unit",
    "resolution_arcsec",
    "temporal_interpretation",
    "temporal_resolution",
    "source_id",
    "source_version",
    "dataset_version",
    "query_lat",
    "query_lon",
    "cell_lat",
    "cell_lon",
    "data_basis",
    "geometry_type",
    "month",
    "period_start",
    "period_end",
    "provisional",
)
# Formerly known label gaps (resolved by serving the pipeline records directly).
LABEL_FIELDS = {
    "record_id": "pipeline ids have no ':annual' suffix",
    "source_product": "pipeline uses the archive stem",
    "variable_name": "pipeline says 'PV power potential'",
    "period_description": "pipeline uses its own period string",
}


def _pipeline_record(place):
    served = get_pilot_pvout_record(place)
    record = POINTS.get((served["query_lat"], served["query_lon"]))
    assert record is not None, f"{place}: no pipeline record at the served coordinates"
    return served, record


def test_snapshot_is_the_validated_release():
    assert len(SNAPSHOT) == 27 and len(POINTS) == 26 and len(AREAS) == 1
    assert len(PLACES) == 26


@pytest.mark.parametrize("place", PLACES)
def test_server_values_and_semantics_match_pipeline(place):
    served, record = _pipeline_record(place)
    for key in DATA_FIELDS:
        a, b = served[key], record[key]
        if isinstance(b, float):
            assert type(a) is float and math.isclose(a, b, rel_tol=0, abs_tol=1e-9), key
        else:
            assert a == b, key
    if record["status"] != "available":
        assert served["value"] is None and served["reason"] == record["reason"]


def test_reykjavik_nodata_is_preserved_by_both():
    served, record = _pipeline_record("Reykjavik, Iceland")
    assert record["value"] is None and record["reason"] == "masked_in_bounds"
    assert served["value"] is None and served["status"] == "unavailable"
    assert served["reason"] == "masked_in_bounds"


@pytest.mark.parametrize("field", sorted(LABEL_FIELDS), ids=lambda f: f)
def test_server_labels_match_pipeline(field):
    served, record = _pipeline_record("Fairfax, VA (GMU)")
    assert served[field] == record[field], LABEL_FIELDS[field]


@pytest.mark.parametrize("place", PLACES)
def test_server_record_is_identical_to_pipeline_record(place):
    served, record = _pipeline_record(place)
    assert served == record


def test_server_serves_the_virginia_area_statistic():
    area = AREAS[0]
    assert area["n_valid"] == 345750 and area["completeness"] == "partial"
    served = get_area_statistic_record(area["area_name"])
    assert served == area
