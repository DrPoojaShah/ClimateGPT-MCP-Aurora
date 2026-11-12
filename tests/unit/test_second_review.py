"""01A-173: blank second sheet and three-way agreement report. All verdicts here
are synthetic test data."""

import pytest

from scripts.evaluation import campaign_grading as cg
from scripts.evaluation import second_review as sr


def run(sample, verdict, human=None):
    out = {
        "run_key": "mcp:%s:r1" % sample,
        "id": "B%s" % sample,
        "category": "A",
        "difficulty": "easy",
        "history": [],
        "question": "question %s" % sample,
        "earlier_response": "",
        "final_response": "answer %s" % sample,
        "answer_verdict": verdict,
        "answer_graded_by": "runner_01A-153.2",
        "runner_answer": {"reasons": ["wrong_value"] if verdict == "fail" else []},
        "checklist": None,
    }
    if human:
        out["human"] = human
    return out


def build(grader, first, second):
    """Graded file, key and two filled sheets from three verdict lists."""
    ids = ["S%02d" % i for i in range(1, len(grader) + 1)]
    graded = {"runs": [run(s, v) for s, v in zip(ids, grader)], "question_banks": []}
    key = {
        "seed": 172,
        "samples": [{"sample_id": s, "run_key": "mcp:%s:r1" % s} for s in ids],
    }
    sheets = []
    for verdicts, name in ((first, "alice"), (second, "bob")):
        rows = sr.blank_sheet(graded, key)
        for row, verdict in zip(rows, verdicts):
            row.update(human_verdict=verdict, human_note="why", reviewer=name)
        sheets.append(rows)
    return graded, key, sheets[0], sheets[1]


def test_blank_sheet_is_the_same_sample_with_no_verdicts_or_mode():
    graded, key, _, _ = build(["pass", "fail"], ["pass", "fail"], ["pass", "fail"])
    rows = sr.blank_sheet(graded, key)
    assert [r["sample_id"] for r in rows] == ["S01", "S02"]
    for row in rows:
        assert set(row) == set(cg.SAMPLE_COLUMNS)
        assert not (row["human_verdict"] or row["human_note"] or row["reviewer"])
    text = repr(rows)
    assert "wrong_value" not in text and "mcp:" not in text


def test_all_three_comparisons_have_percent_kappa_and_counts():
    # S01-S06 pass and S07-S10 fail for the grader; R1 differs on S01, R2 on S10.
    grader = ["pass"] * 6 + ["fail"] * 4
    first = ["fail"] + ["pass"] * 5 + ["fail"] * 4
    second = ["pass"] * 6 + ["fail"] * 3 + ["pass"]
    data = sr.report(*build(grader, first, second))
    c = data["comparisons"]
    assert c["reviewer_1_vs_grader"]["exact_agreement"] == 0.9
    assert c["reviewer_2_vs_grader"]["exact_agreement"] == 0.9
    assert c["reviewer_1_vs_reviewer_2"]["agree"] == 8
    # po 0.8; pe (0.5 x 0.7) + (0.5 x 0.3) = 0.5, so kappa = 0.6
    assert c["reviewer_1_vs_reviewer_2"]["kappa"] == pytest.approx(0.6)
    assert c["reviewer_1_vs_reviewer_2"]["counts"]["fail_pass"] == 2
    assert [d["sample_id"] for d in data["disagreements"]] == ["S01", "S10"]
    assert data["grader_meets_target"]


def test_grader_only_disagreement_is_listed_and_kappa_undefined_when_constant():
    data = sr.report(*build(["fail", "pass"], ["pass", "pass"], ["pass", "pass"]))
    assert [d["sample_id"] for d in data["disagreements"]] == ["S01"]
    assert data["disagreements"][0]["grader_reasons"] == ["wrong_value"]
    assert data["comparisons"]["reviewer_1_vs_reviewer_2"]["kappa"] is None
    assert not data["grader_meets_target"]


def test_exit_criteria_need_thirty_answers_and_reasons():
    verdicts = ["pass"] * 30
    graded, key, first, second = build(verdicts, verdicts, verdicts)
    data = sr.report(graded, key, first, second)
    assert all(c["met"] for c in data["exit_criteria"])

    small = sr.report(*build(["pass"] * 29, ["pass"] * 29, ["pass"] * 29))
    assert not small["exit_criteria"][0]["met"]

    second[3]["human_verdict"] = "fail"
    second[3]["human_note"] = ""
    data = sr.report(graded, key, first, second)
    assert data["disagreements_without_a_reason"] == ["S04"]
    assert not data["exit_criteria"][3]["met"]


def test_unscored_rows_are_reported_and_left_out():
    graded, key, first, second = build(["pass"] * 3, ["pass"] * 3, ["pass"] * 3)
    second[1]["human_verdict"] = ""
    data = sr.report(graded, key, first, second)
    assert data["unscored"]["reviewer_2"] == ["S02"]
    assert data["scored_by_both"] == 2
    assert data["comparisons"]["reviewer_1_vs_reviewer_2"]["n"] == 2
    assert data["comparisons"]["reviewer_1_vs_grader"]["n"] == 3


def test_refuses_different_samples_changed_text_and_one_person_twice():
    graded, key, first, second = build(["pass"] * 2, ["pass"] * 2, ["pass"] * 2)
    with pytest.raises(ValueError, match="sample ids"):
        sr.report(graded, key, first, second[:1])
    changed = [dict(r) for r in second]
    changed[0]["answer"] = "edited"
    with pytest.raises(ValueError, match="answer differs"):
        sr.report(graded, key, first, changed)
    same = [dict(r, reviewer="alice") for r in second]
    with pytest.raises(ValueError, match="alice reviewed both"):
        sr.report(graded, key, first, same)


def test_reviewer_who_saw_a_sampled_run_in_the_flagged_sheet_is_not_blind():
    graded, key, first, second = build(["pass"] * 2, ["pass"] * 2, ["pass"] * 2)
    graded["runs"][1]["human"] = {"reviewer": "bob"}
    data = sr.report(graded, key, first, second)
    assert data["reviewed_in_flagged_sheet"] == [
        {"sample_id": "S02", "reviewer": "bob"}
    ]
    assert not data["exit_criteria"][2]["met"]


def test_markdown_lists_the_figures_and_escapes_notes():
    graded, key, first, second = build(["pass", "pass"], ["pass", "fail"], ["pass"] * 2)
    first[1]["human_note"] = "unit | missing\nentirely"
    text = sr.report_markdown(sr.report(graded, key, first, second))
    assert "Reviewer 1 (alice) vs Reviewer 2 (bob)" in text
    assert "50.0 %" in text and "not met" in text
    assert "unit \\| missing entirely" in text


def test_sheet_saved_by_excel_with_a_byte_order_mark_is_read(tmp_path):
    graded, key, first, _ = build(["pass"], ["pass"], ["pass"])
    path = tmp_path / "excel.csv"
    cg.write_csv(first, path, cg.SAMPLE_COLUMNS)
    path.write_bytes(b"\xef\xbb\xbf" + path.read_bytes())
    assert sr.read_sheet(path)[0]["sample_id"] == "S01"


def test_command_line_writes_both_reports(tmp_path, capsys):
    verdicts = ["pass"] * 30
    graded, key, first, second = build(verdicts, verdicts, verdicts)
    paths = {n: tmp_path / (n + ".json") for n in ("graded", "key")}
    cg._write_json(graded, paths["graded"])
    cg._write_json(key, paths["key"])
    blank = tmp_path / "blank.csv"
    args = ["--graded", str(paths["graded"]), "--key", str(paths["key"])]
    assert sr.main(["sheet"] + args + ["--out", str(blank)]) == 0
    assert len(cg.read_csv(blank)) == 30
    one, two = tmp_path / "1.csv", tmp_path / "2.csv"
    cg.write_csv(first, one, cg.SAMPLE_COLUMNS)
    cg.write_csv(second, two, cg.SAMPLE_COLUMNS)
    out = tmp_path / "agreement"
    code = sr.main(
        ["report"]
        + args
        + ["--first", str(one), "--second", str(two), "--out", str(out)]
    )
    assert code == 0
    assert out.with_suffix(".md").exists()
    assert len(cg._read_json(out.with_suffix(".json"))["second_sheet_sha256"]) == 64
    capsys.readouterr()
