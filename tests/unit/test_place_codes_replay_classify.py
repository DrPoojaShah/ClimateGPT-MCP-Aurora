"""The Campaign 1 replay must count a lost success as a regression."""

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "data" / "place_codes_campaign1_replay.py"
spec = importlib.util.spec_from_file_location("place_replay", SCRIPT)
replay = importlib.util.module_from_spec(spec)
spec.loader.exec_module(replay)

OK = {"structuredContent": {"status": "ok", "value": 1}}
OLD_ERROR = {"isError": True, "structuredContent": {"status": "error"}}
PLACE_ERROR = {
    "isError": True,
    "structuredContent": {
        "status": "error",
        "place_error": {"kind": "unknown"},
    },
}


def test_same_and_now_resolves():
    assert replay.classify(OK, OK) == "same"
    assert replay.classify(OLD_ERROR, OK) == "now_resolves"


def test_error_made_structured_is_not_a_regression():
    assert replay.classify(OLD_ERROR, PLACE_ERROR) == "now_structured_error"


def test_success_turned_into_place_error_is_a_regression():
    assert replay.classify(OK, PLACE_ERROR) == "regression"
