"""Tests for read-only NASA POWER MCP data access (task 01A-116)."""

import asyncio
import csv
import json
from datetime import date, timedelta

import pytest

from src.mcp.nasa_power_data import (
    MAX_DAYS,
    PARAMETER_CODES,
    NasaPowerDataError,
    NasaPowerRequestError,
    NasaPowerTemporalError,
    get_daily_records,
    list_parameter_names,
    list_places,
    load_pointer,
)
from src.preprocessing.nasa_power_update import COLUMNS
from src.schema.output_record import validate_record


def _row(place, parameter, day, value, status="available", reason=""):
    return {
        "place": place,
        "query_lat": 38.829,
        "query_lon": -77.307,
        "grid_lat": 38.829,
        "grid_lon": -77.307,
        "parameter": parameter,
        "date": day,
        "value": value,
        "status": status,
        "reason": reason,
        "unit": "kWh/m2/day" if "SW_DWN" in parameter else "degC",
        "source_unit": "kW-hr/m^2/day" if "SW_DWN" in parameter else "C",
        "community": "RE",
        "api_version": "v2.10.0",
        "sources": "MERRA2;POWER;SYN1DEG",
        "time_standard": "LST",
        "provisional": "false",
        "retrieved_at": "2026-10-13T19:19:14Z",
    }


@pytest.fixture
def store(tmp_path):
    version = "nasa-power-test-version"
    relative = f"versions/{version}/nasa_power_daily.csv"
    data_path = tmp_path / relative
    data_path.parent.mkdir(parents=True)

    rows = [
        _row(
            "Fairfax, VA (GMU)",
            "ALLSKY_SFC_SW_DWN",
            "2026-01-01",
            2.5,
        ),
        _row(
            "Fairfax, VA (GMU)",
            "ALLSKY_SFC_SW_DWN",
            "2026-01-02",
            2.7,
        ),
        _row(
            "Fairfax, VA (GMU)",
            "T2M",
            "2026-01-01",
            4.0,
        ),
        _row(
            "Fairfax, VA (GMU)",
            "T2M",
            "2026-01-02",
            "",
            status="unavailable",
            reason="source_fill_value",
        ),
        _row(
            "Reykjavik, Iceland",
            "ALLSKY_SFC_SW_DWN",
            "2026-01-01",
            0.4,
        ),
    ]

    with data_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)

    latest = {code: "2026-01-31" for code in PARAMETER_CODES.values()}
    pointer = {
        "data_path": relative,
        "dataset_version": version,
        "latest_validated_date": latest,
    }
    (tmp_path / "current.json").write_text(
        json.dumps(pointer),
        encoding="utf-8",
    )
    return tmp_path


def test_duplicated_day_does_not_stand_in_for_a_missing_day(store):
    data_path = store / "versions/nasa-power-test-version/nasa_power_daily.csv"
    with data_path.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    for row in rows:
        if row["parameter"] == "ALLSKY_SFC_SW_DWN" and row["date"] == "2026-01-02":
            row["date"] = "2026-01-01"
    with data_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)

    with pytest.raises(NasaPowerDataError, match="incomplete"):
        get_daily_records(
            place="Fairfax, VA (GMU)",
            parameters=["solar_irradiance_all_sky"],
            start_date="2026-01-01",
            end_date="2026-01-02",
            store=store,
        )


def test_public_parameter_names_are_exactly_the_approved_seven():
    assert list_parameter_names() == [
        "solar_irradiance_all_sky",
        "solar_irradiance_clear_sky",
        "cloud_amount",
        "air_temperature_mean",
        "air_temperature_daily_maximum",
        "air_temperature_daily_minimum",
        "precipitation",
    ]


def test_lists_canonical_places_from_the_published_store(store):
    assert list_places(store) == [
        "Fairfax, VA (GMU)",
        "Reykjavik, Iceland",
    ]


def test_returns_real_direct_records_and_preserves_unavailable(store):
    result = get_daily_records(
        place="Fairfax, VA (GMU)",
        parameters=[
            "solar_irradiance_all_sky",
            "air_temperature_mean",
        ],
        start_date="2026-01-01",
        end_date="2026-01-02",
        store=store,
    )

    assert result["dataset_version"] == "nasa-power-test-version"
    assert result["temporal_resolution"] == "daily"
    assert len(result["parameter_series"]) == 2
    assert sum(len(series["values"]) for series in result["parameter_series"]) == 4

    temperature = next(
        series for series in result["parameter_series"] if series["layer"] == "T2M"
    )
    assert temperature["unit"] == "degC"
    assert temperature["value_fields"] == [
        "date",
        "value",
        "status",
        "reason",
        "provisional",
        "temporal_interpretation",
    ]

    values = [
        dict(zip(temperature["value_fields"], row)) for row in temperature["values"]
    ]
    unavailable = next(row for row in values if row["date"] == "2026-01-02")
    assert unavailable["status"] == "unavailable"
    assert unavailable["value"] is None
    assert unavailable["reason"] == "source_fill_value"


def test_compact_result_losslessly_represents_every_adr_field(store):
    from src.schema.output_record import FIELDS

    result = get_daily_records(
        place="Fairfax, VA (GMU)",
        parameters=["solar_irradiance_all_sky"],
        start_date="2026-01-01",
        end_date="2026-01-02",
        store=store,
    )

    series = result["parameter_series"][0]
    represented = (
        set(result["metadata"])
        | set(series)
        | set(series["value_fields"])
        | set(result["derived_fields"])
    )
    represented -= {
        "parameter",
        "value_fields",
        "values",
    }

    assert set(FIELDS) - represented == set()

    first = dict(zip(series["value_fields"], series["values"][0]))
    derived = result["derived_fields"]

    assert (
        derived["record_id"].format(
            layer=series["layer"],
            date=first["date"],
        )
        == "power:ALLSKY_SFC_SW_DWN:fairfax--va--gmu:2026-01-01"
    )
    assert derived["period_start"] == "date"
    assert derived["period_end"] == "date"


def test_31_day_one_parameter_mcp_result_is_under_4_kb(
    store,
    monkeypatch,
):
    pointer = load_pointer(store)
    data_path = store / pointer["data_path"]

    with data_path.open("a", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS)
        for day_number in range(3, 32):
            writer.writerow(
                _row(
                    "Fairfax, VA (GMU)",
                    "ALLSKY_SFC_SW_DWN",
                    f"2026-01-{day_number:02d}",
                    2.5 + day_number / 100,
                )
            )

    series = get_daily_records(
        place="Fairfax, VA (GMU)",
        parameters=["solar_irradiance_all_sky"],
        start_date="2026-01-01",
        end_date="2026-01-31",
        store=store,
    )

    import src.mcp.server as server_module

    monkeypatch.setattr(
        server_module,
        "get_daily_records",
        lambda **_arguments: series,
    )

    result = _call_nasa(
        {
            "place": "Fairfax, VA (GMU)",
            "parameters": ["solar_irradiance_all_sky"],
            "start_date": "2026-01-01",
            "end_date": "2026-01-31",
        }
    )

    response_bytes = len(result.content[0].text.encode("utf-8"))

    assert result.is_error is False
    assert len(series["parameter_series"]) == 1
    assert len(series["parameter_series"][0]["values"]) == 31
    assert response_bytes < 4 * 1024, response_bytes


@pytest.mark.parametrize(
    "parameters, message",
    [
        ([], "At least one"),
        (
            [
                "solar_irradiance_all_sky",
                "air_temperature_mean",
                "precipitation",
                "cloud_amount",
            ],
            "At most 3",
        ),
        (
            ["air_temperature_mean", "air_temperature_mean"],
            "must not be repeated",
        ),
        (["not_approved"], "Unsupported NASA POWER parameter"),
    ],
)
def test_rejects_invalid_parameter_lists(store, parameters, message):
    with pytest.raises(NasaPowerRequestError, match=message):
        get_daily_records(
            "Fairfax, VA (GMU)",
            parameters,
            "2026-01-01",
            "2026-01-01",
            store,
        )


@pytest.mark.parametrize(
    "start, end, message",
    [
        ("2026/01/01", "2026-01-02", "YYYY-MM-DD"),
        ("2026-01-02", "2026-01-01", "on or after"),
    ],
)
def test_rejects_malformed_or_reversed_dates(store, start, end, message):
    with pytest.raises(NasaPowerRequestError, match=message):
        get_daily_records(
            "Fairfax, VA (GMU)",
            ["solar_irradiance_all_sky"],
            start,
            end,
            store,
        )


def test_rejects_more_than_31_inclusive_days(store):
    start = date(2026, 1, 1)
    end = start + timedelta(days=MAX_DAYS)

    with pytest.raises(NasaPowerRequestError, match="At most 31"):
        get_daily_records(
            "Fairfax, VA (GMU)",
            ["solar_irradiance_all_sky"],
            start.isoformat(),
            end.isoformat(),
            store,
        )


@pytest.mark.parametrize(
    "start, end",
    [
        ("2000-12-31", "2000-12-31"),
        ("2026-02-01", "2026-02-01"),
    ],
)
def test_outside_published_temporal_range_is_unsupported(store, start, end):
    with pytest.raises(NasaPowerTemporalError):
        get_daily_records(
            "Fairfax, VA (GMU)",
            ["solar_irradiance_all_sky"],
            start,
            end,
            store,
        )


def test_parameter_specific_latest_date_controls_joint_range(store):
    pointer_path = store / "current.json"
    pointer = json.loads(pointer_path.read_text(encoding="utf-8"))
    pointer["latest_validated_date"]["CLOUD_AMT"] = "2026-01-05"
    pointer_path.write_text(json.dumps(pointer), encoding="utf-8")

    with pytest.raises(NasaPowerTemporalError, match="2026-01-05"):
        get_daily_records(
            "Fairfax, VA (GMU)",
            ["solar_irradiance_all_sky", "cloud_amount"],
            "2026-01-06",
            "2026-01-06",
            store,
        )


def test_unknown_place_is_not_substituted(store):
    with pytest.raises(NasaPowerRequestError, match="not in"):
        get_daily_records(
            "Unknown Place",
            ["solar_irradiance_all_sky"],
            "2026-01-01",
            "2026-01-01",
            store,
        )


def test_missing_requested_rows_are_data_failure(store):
    with pytest.raises(NasaPowerDataError, match="incomplete"):
        get_daily_records(
            "Fairfax, VA (GMU)",
            ["solar_irradiance_all_sky"],
            "2026-01-01",
            "2026-01-03",
            store,
        )


def test_missing_or_malformed_pointer_is_data_failure(tmp_path):
    with pytest.raises(NasaPowerDataError):
        load_pointer(tmp_path)

    (tmp_path / "current.json").write_text("{}", encoding="utf-8")
    with pytest.raises(NasaPowerDataError):
        load_pointer(tmp_path)


# ---------------------------------------------------------------------------
# MCP server boundary
# ---------------------------------------------------------------------------


def _call_nasa(arguments):
    from src.mcp.server import server

    return asyncio.run(
        server.call_tool(
            "get_nasa_power_daily_solar_and_weather_at_location",
            arguments,
        )
    )


def test_nasa_power_mcp_schema_advertises_bounded_contract():
    from src.mcp.server import server

    tools = {tool.name: tool for tool in asyncio.run(server.list_tools())}
    tool = tools["get_nasa_power_daily_solar_and_weather_at_location"]
    schema = tool.input_schema
    properties = schema["properties"]

    assert schema["additionalProperties"] is False
    assert set(schema["required"]) == {
        "place",
        "parameters",
        "start_date",
        "end_date",
    }
    assert len(properties["place"]["enum"]) == 26
    assert properties["parameters"]["minItems"] == 1
    assert properties["parameters"]["maxItems"] == 3
    assert properties["parameters"]["uniqueItems"] is True
    assert properties["parameters"]["items"]["enum"] == list_parameter_names()
    assert properties["temporal_resolution"]["enum"] == [
        "daily",
        "hourly",
        "monthly",
    ]


def test_nasa_power_mcp_forwards_valid_bounded_request(monkeypatch):
    import src.mcp.server as server_module

    expected = {
        "source": "nasa_power",
        "temporal_resolution": "daily",
        "records": [{"status": "available", "value": 5.5}],
    }
    received = {}

    def fake_get_daily_records(**arguments):
        received.update(arguments)
        return expected

    monkeypatch.setattr(
        server_module,
        "get_daily_records",
        fake_get_daily_records,
    )

    result = _call_nasa(
        {
            "place": "Fairfax, VA (GMU)",
            "parameters": ["solar_irradiance_all_sky"],
            "start_date": "2026-01-01",
            "end_date": "2026-01-02",
        }
    )

    assert result.is_error is False
    content = result.structured_content
    assert content["series"] == expected
    assert content["series"]["source"] == "nasa_power"
    assert content["series"]["temporal_resolution"] == "daily"
    assert content["series"]["records"] == expected["records"]
    assert len(content["limitations"]) == 3
    assert (
        content["source_details_tool"]
        == "list_available_solar_and_weather_data_sources_and_locations"
    )
    assert json.loads(result.content[0].text) == content
    assert received == {
        "place": "Fairfax, VA (GMU)",
        "parameters": ["solar_irradiance_all_sky"],
        "start_date": "2026-01-01",
        "end_date": "2026-01-02",
    }


@pytest.mark.parametrize("resolution", ["hourly", "monthly"])
def test_nasa_power_mcp_explicitly_rejects_unimplemented_resolutions(
    monkeypatch,
    resolution,
):
    import src.mcp.server as server_module

    def must_not_read_data(**_arguments):
        raise AssertionError("Unsupported resolution must not read the data store.")

    monkeypatch.setattr(
        server_module,
        "get_daily_records",
        must_not_read_data,
    )

    result = _call_nasa(
        {
            "place": "Fairfax, VA (GMU)",
            "parameters": ["solar_irradiance_all_sky"],
            "start_date": "2026-01-01",
            "end_date": "2026-01-02",
            "temporal_resolution": resolution,
        }
    )

    assert result.is_error is False
    assert result.structured_content["status"] == "unsupported"
    assert result.structured_content["value"] is None
    assert result.structured_content["reason"] == "temporal_not_available"


@pytest.mark.parametrize(
    "exception, expected_is_error, expected_status, expected_reason",
    [
        (
            NasaPowerRequestError("invalid request"),
            True,
            "error",
            "invalid_parameter",
        ),
        (
            NasaPowerTemporalError("outside available period"),
            False,
            "unsupported",
            "temporal_not_available",
        ),
        (
            NasaPowerDataError("private path must not leak"),
            True,
            "error",
            "data_access_failure",
        ),
    ],
)
def test_nasa_power_mcp_maps_failures_to_safe_statuses(
    monkeypatch,
    exception,
    expected_is_error,
    expected_status,
    expected_reason,
):
    import src.mcp.server as server_module

    def fail(**_arguments):
        raise exception

    monkeypatch.setattr(server_module, "get_daily_records", fail)

    result = _call_nasa(
        {
            "place": "Fairfax, VA (GMU)",
            "parameters": ["solar_irradiance_all_sky"],
            "start_date": "2026-01-01",
            "end_date": "2026-01-02",
        }
    )

    assert result.is_error is expected_is_error
    assert result.structured_content["status"] == expected_status
    assert result.structured_content["value"] is None
    assert result.structured_content["reason"] == expected_reason
    assert "private path must not leak" not in result.content[0].text


@pytest.mark.parametrize(
    "invalid_date",
    [
        "20261001",
        "2026-W41-1",
        "2026-1-01",
        "2026-01-1",
    ],
)
def test_strict_date_format_rejects_other_iso_representations(
    store,
    invalid_date,
):
    with pytest.raises(
        NasaPowerRequestError,
        match="must use YYYY-MM-DD format",
    ):
        get_daily_records(
            "Fairfax, VA (GMU)",
            ["solar_irradiance_all_sky"],
            invalid_date,
            "2026-01-02",
            store,
        )


def test_mcp_date_schema_advertises_calendar_date_pattern():
    from src.mcp.server import server

    tools = {tool.name: tool for tool in asyncio.run(server.list_tools())}
    tool = tools["get_nasa_power_daily_solar_and_weather_at_location"]
    properties = tool.input_schema["properties"]

    assert properties["start_date"]["pattern"] == r"^\d{4}-\d{2}-\d{2}$"
    assert properties["end_date"]["pattern"] == r"^\d{4}-\d{2}-\d{2}$"


def test_combined_discovery_preserves_gsa_when_nasa_store_is_missing(
    monkeypatch,
):
    import src.mcp.server as server_module

    def missing_nasa_store(_store):
        raise NasaPowerDataError("simulated missing NASA POWER store")

    monkeypatch.setattr(
        server_module,
        "load_nasa_power_pointer",
        missing_nasa_store,
    )

    result = asyncio.run(
        server_module.server.call_tool(
            "list_available_solar_and_weather_data_sources_and_locations",
            {},
        )
    )

    assert result.is_error is False
    assert [source["source"] for source in result.structured_content["sources"]] == [
        "global_solar_atlas"
    ]


def test_discovery_describes_coverage_period_resolution_and_declined_requests(
    monkeypatch,
):
    # 01A-132 R-L5: one discovery call describes both sources
    import src.mcp.server as server_module

    def fake_pointer(_store):
        return {
            "dataset_version": "nasa-power-test-version",
            "latest_validated_date": {
                code: "2026-10-01" for code in server_module.PARAMETER_CODES.values()
            },
        }

    monkeypatch.setattr(server_module, "load_nasa_power_pointer", fake_pointer)
    monkeypatch.setattr(
        server_module, "list_nasa_power_places", lambda: ["Fairfax, VA (GMU)"]
    )

    result = asyncio.run(
        server_module.server.call_tool(
            "list_available_solar_and_weather_data_sources_and_locations",
            {},
        )
    )

    assert result.is_error is False
    sources = {s["source"]: s for s in result.structured_content["sources"]}
    assert set(sources) == {"global_solar_atlas", "nasa_power"}
    for source in sources.values():
        assert source["locations"]
        assert source["period"]
        assert source["unsupported_request_types"]
        for parameter in source["parameters"]:
            assert parameter["unit"]
            assert parameter["resolution_arcsec"] > 0
    assert "forecasts" in sources["nasa_power"]["unsupported_request_types"]
    for parameter in sources["nasa_power"]["parameters"]:
        assert parameter["available_from"] == "2001-01-01"
        assert parameter["available_through"] == "2026-10-01"


def test_explicit_nasa_discovery_reports_missing_store_as_data_failure(
    monkeypatch,
):
    import src.mcp.server as server_module

    def missing_nasa_store(_store):
        raise NasaPowerDataError("simulated missing NASA POWER store")

    monkeypatch.setattr(
        server_module,
        "load_nasa_power_pointer",
        missing_nasa_store,
    )

    result = asyncio.run(
        server_module.server.call_tool(
            "list_available_solar_and_weather_data_sources_and_locations",
            {"source": "nasa_power"},
        )
    )

    assert result.is_error is True
    assert result.structured_content["reason"] == "data_access_failure"


# ---------------------------------------------------------------- 01A-212


@pytest.fixture
def store_reads(monkeypatch):
    """Count full reads of a published data file for the place list."""
    import src.mcp.nasa_power_data as data

    reads = []
    read = data._read_store_places

    def counting(data_path):
        reads.append(data_path)
        return read(data_path)

    monkeypatch.setattr(data, "_read_store_places", counting)
    monkeypatch.setattr(data, "_PLACE_CACHE", {})
    return reads


def test_place_list_is_read_once_per_store_version(store, store_reads):
    first = list_places(store)
    for _ in range(5):
        assert list_places(store) == first
    assert first == ["Fairfax, VA (GMU)", "Reykjavik, Iceland"]
    assert len(store_reads) == 1


def test_store_set_in_the_environment_is_not_scanned_on_every_call(
    store, store_reads, monkeypatch
):
    monkeypatch.setenv("NASA_POWER_STORE", str(store))
    assert list_places() == list_places() == list_places(store)
    assert len(store_reads) == 1


def test_a_changed_data_file_is_read_again(store, store_reads):
    assert "Nairobi, Kenya" not in list_places(store)
    pointer = load_pointer(store)
    data_path = store / pointer["data_path"]
    with data_path.open("a", newline="", encoding="utf-8") as handle:
        csv.DictWriter(handle, fieldnames=COLUMNS).writerow(
            _row("Nairobi, Kenya", "T2M", "2026-01-01", 20.0)
        )
    assert "Nairobi, Kenya" in list_places(store)
    assert len(store_reads) == 2


def test_a_new_store_version_is_read_again(store, store_reads):
    list_places(store)
    pointer = load_pointer(store)
    new = "versions/nasa-power-next/nasa_power_daily.csv"
    (store / new).parent.mkdir(parents=True)
    (store / new).write_text(
        (store / pointer["data_path"]).read_text(encoding="utf-8"), encoding="utf-8"
    )
    (store / "current.json").write_text(
        json.dumps({**pointer, "data_path": new}), encoding="utf-8"
    )
    assert list_places(store) == ["Fairfax, VA (GMU)", "Reykjavik, Iceland"]
    assert len(store_reads) == 2


def test_returned_list_cannot_change_the_cache(store, store_reads):
    places = list_places(store)
    places.append("Atlantis")
    assert "Atlantis" not in list_places(store)


def test_store_errors_are_still_raised_and_not_cached(store, store_reads):
    pointer = load_pointer(store)
    data_path = store / pointer["data_path"]
    data_path.write_text(",".join(COLUMNS) + "\n", encoding="utf-8")
    for _ in range(2):
        with pytest.raises(NasaPowerDataError, match="no places"):
            list_places(store)
    assert len(store_reads) == 2


def test_server_tool_calls_do_not_rescan_the_store(store, store_reads, monkeypatch):
    import src.mcp.server as server_module

    monkeypatch.setenv("NASA_POWER_STORE", str(store))
    arguments = {
        "place": "Fairfax, VA (GMU)",
        "parameters": ["solar_irradiance_all_sky"],
        "start_date": "2026-01-01",
        "end_date": "2026-01-02",
    }
    results = [
        asyncio.run(
            server_module.server.call_tool(
                "get_nasa_power_daily_solar_and_weather_at_location", arguments
            )
        )
        for _ in range(3)
    ]
    assert all(r.is_error is False for r in results)
    assert results[0].structured_content == results[2].structured_content
    assert len(store_reads) == 1
