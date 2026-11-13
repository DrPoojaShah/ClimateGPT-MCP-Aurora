"""01A-178: the cannot-answer inventory and its check."""

from scripts.evaluation import cannot_answer_check as cac
from src.mcp import tool_descriptions as describe

V1 = {
    cac.GSA_POINT: describe.GSA_AT_LOCATION,
    cac.GSA_AREA: describe.GSA_AREA_MEAN,
    cac.DISCOVERY: describe.DISCOVERY,
    cac.NASA_DAILY: describe.NASA_POWER_DAILY,
    cac.GSA_COMPARE: describe.GSA_COMPARE,
    cac.NASA_SEASONAL: describe.NASA_SEASONAL_CYCLE,
    cac.NASA_PERIODS: describe.NASA_PERIOD_COMPARE,
}


def test_every_inventory_quote_is_in_the_v1_text():
    # The inventory cannot drift from v1: each quote is there word for word.
    for item in cac.INVENTORY:
        assert cac.normalise(item.v1) in cac.normalise(V1[item.tool]), item.id


def test_every_keep_phrase_comes_from_its_v1_quote_or_text():
    for item in cac.INVENTORY:
        for phrase in item.keep:
            assert cac.normalise(phrase) in cac.normalise(V1[item.tool]), (
                item.id,
                phrase,
            )


def test_inventory_ids_are_unique_and_cover_every_tool():
    ids = [item.id for item in cac.INVENTORY]
    assert len(ids) == len(set(ids))
    assert {item.tool for item in cac.INVENTORY} == set(V1)


def test_every_cannot_answer_line_of_v1_is_in_the_inventory():
    # Each "Cannot answer:" line is covered item by item.
    for tool, text in V1.items():
        if "Cannot answer:" not in text:
            continue
        line = cac.normalise(text.split("Cannot answer:", 1)[1].split("\n\n")[0])
        covered = [
            cac.normalise(item.v1) for item in cac.INVENTORY if item.tool == tool
        ]
        for clause in ("whether or where to install", "costs"):
            if clause in line:
                assert any(clause in quote for quote in covered), (tool, clause)


def test_v1_keeps_every_statement():
    assert all(row["kept"] for row in cac.check(V1))


def test_a_dropped_or_reworded_statement_is_reported():
    shortened = dict(V1)
    shortened[cac.GSA_POINT] = V1[cac.GSA_POINT].replace(", payback or incentives", "")
    shortened[cac.NASA_PERIODS] = V1[cac.NASA_PERIODS].replace(
        "not a projection", "no projection"
    )
    missing = {
        row["id"]: row["missing"] for row in cac.check(shortened) if not row["kept"]
    }
    assert missing == {"P7": ["payback", "incentives"], "T2": ["not a projection"]}


def test_a_statement_moved_into_a_parameter_description_still_counts():
    tools = [
        {
            "name": cac.GSA_AREA,
            "description": V1[cac.GSA_AREA].replace(", not the state border", ""),
            "input_schema": {
                "properties": {
                    "area_name": {"description": "A rectangle, not the state border."}
                }
            },
        }
    ]
    rows = {row["id"]: row for row in cac.check(cac.tool_texts(tools))}
    assert rows["A1"]["kept"] is True
    assert rows["P1"]["missing"] == ["(tool not listed)"]


def test_each_part_of_a_multi_part_statement_is_checked():
    # Dropping any one part of D3, P11, C6, S4 or T4 is reported, not only
    # the "do not estimate" or "without calling a tool" part.
    cases = {
        "D3": (cac.DISCOVERY, "say the data is not available, ", ""),
        "P11": (cac.GSA_POINT, "say so, do not estimate", "do not estimate"),
        "C6": (cac.GSA_COMPARE, "difference null; ", ""),
        "S4": (cac.NASA_SEASONAL, "value null, do not estimate", "do not estimate"),
        "T4": (cac.NASA_PERIODS, "value null, do not estimate", "do not estimate"),
    }
    for item_id, (tool, old, new) in cases.items():
        assert old in V1[tool], item_id
        shortened = dict(V1)
        shortened[tool] = V1[tool].replace(old, new)
        rows = {row["id"]: row for row in cac.check(shortened)}
        assert rows[item_id]["kept"] is False, item_id


def test_only_server_setting_values_are_reported():
    reported = cac.reported_settings(
        {"TEAM_AURORA_TOOL_DESCRIPTIONS": "short-v1", "SOME_API_KEY": "secret"}
    )
    assert reported == {
        "TEAM_AURORA_TOOL_DESCRIPTIONS": "short-v1",
        "SOME_API_KEY": cac.NOT_RECORDED,
    }
