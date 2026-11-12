"""01A-178: the before/after comparison of the core questions."""

from scripts.evaluation import final_version_compare as fvc


def test_bank_id_maps_pilot_ids():
    assert fvc.bank_id("P-B078") == "B078"
    assert fvc.bank_id("P-B047-B048") == "B047"
    assert fvc.bank_id("P-T01") is None


def test_errors_are_left_out_of_the_runs():
    runs = [
        {"id": "B1", "verdict": "pass"},
        {"id": "B1", "verdict": "error"},
        {"id": "B1", "verdict": "fail"},
    ]
    assert fvc.passes_by_question(runs) == {"B1": [True, False]}


def test_counts_use_the_majority_of_runs():
    before = {
        "P-B001": [False, False, True],
        "P-B002": [True, True, True],
        "P-B003": [True, True, False],
        "P-T01": [True],
    }
    after = {
        "B001": [True, True, False],
        "B002": [True, True, False],
        "B003": [False, False, True],
    }
    report = fvc.compare(before, after)
    assert report["left_out"] == ["P-T01"]
    assert (report["fail_to_pass"], report["pass_to_fail"]) == (1, 1)
    assert report["pass_to_pass"] == 1
    assert report["passed_every_run_before_failed_one_after"] == 1
    assert (report["runs_passed_before"], report["runs_passed_after"]) == (6, 5)
