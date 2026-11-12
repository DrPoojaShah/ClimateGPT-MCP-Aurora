"""01A-172: offline campaign grading, flagged-run review, blind sample, table."""

import json
from pathlib import Path

import pytest

from scripts.evaluation import campaign_grading as cg
from scripts.integration import climategpt_mcp_nl as runner

ROOT = Path(__file__).resolve().parents[2]
DRY_RUN = ROOT / "docs/evaluation/01A-169/dry-run-mcp-2026-10-27-evidence.json"
BANK = "docs/testing/01A-151-question-generation/question_bank.csv"


def stored(qid, answer, repeat=1, tools=(), error=None, question="q"):
    return {
        "id": qid,
        "repeat": repeat,
        "question": question,
        "tool_calls": [{"name": t, "mcp_is_error": False} for t in tools],
        "final_response": answer,
        "error": error,
    }


def evidence(tmp_path, name, mode, results):
    path = tmp_path / name
    data = {
        "config": {"mode": mode, "question_bank": BANK, "commit": "abc", "repeats": 3},
        "execution": {"aborted": None},
        "results": results,
    }
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


@pytest.fixture
def campaign(tmp_path):
    """B001 (value 4.01, one tool) and B003 (a decline), three repeats per mode."""
    good, bad = "Fairfax: 4.01 kWh/kWp/day.", "Fairfax: 5.70 kWh/kWp/day."
    decline = "That is not available: the data has no monthly PVOUT values."
    base = [
        stored("B001", bad, 1),
        stored("B001", bad, 2),
        stored("B001", good, 3),
        stored("B003", decline, 1),
        stored("B003", decline, 2),
        stored("B003", None, 3, error="http_error"),
    ]
    mcp = [stored("B001", good, r, tools=[runner.AT_LOCATION]) for r in (1, 2, 3)] + [
        stored("B003", decline, r) for r in (1, 2, 3)
    ]
    return [
        evidence(tmp_path, "baseline.json", runner.MODE_BASELINE, base),
        evidence(tmp_path, "mcp.json", runner.MODE_MCP, mcp),
    ]


def test_every_run_gets_three_verdicts_and_errors_stay_out(campaign):
    graded = cg.grade_evidence(campaign)
    assert len(graded["runs"]) == 12
    for run in graded["runs"]:
        assert run["answer_verdict"] and run["tool_verdict"] and run["verdict"]
    error = [r for r in graded["runs"] if r["verdict"] == "error"]
    assert [r["id"] for r in error] == ["B003"]
    assert not error[0]["flags"]
    res = cg.results(graded)
    base = res["summary"][runner.MODE_BASELINE]
    assert (base["runs"], base["scored"], base["errors_excluded"]) == (6, 5, 1)
    assert base["pass"] == 3 and base["tool_pass"] is None
    assert res["summary"][runner.MODE_MCP]["pass"] == 6
    assert [e["id"] for e in res["errors"]] == ["B003"]


def test_change_from_baseline_to_mcp_uses_the_majority_of_repeats(campaign):
    res = cg.results(cg.grade_evidence(campaign))
    change = {r["id"]: r["change"] for r in res["change"]["per_question"]}
    assert change == {"B001": "improved", "B003": "unchanged"}
    assert res["change"]["totals"] == {"improved": 1, "unchanged": 1}


def test_table_has_every_dimension_and_the_change_column(campaign):
    graded = cg.grade_evidence(campaign)
    md = cg.table_markdown(graded, cg.results(graded))
    for heading in ("category", "difficulty", "persona", "application family"):
        assert "## Pass rate by %s" % heading in md
    assert "| Pass rate | 3/5 (60.0 %) +1 err | 6/6 (100.0 %) | +40.0 pts |" in md
    rows = cg.table_rows(cg.results(graded))
    assert {r["dimension"] for r in rows} == {
        "all",
        "category",
        "difficulty",
        "persona",
        "application_family",
    }


def test_same_run_twice_in_one_file_is_refused(tmp_path):
    path = evidence(
        tmp_path,
        "dup.json",
        runner.MODE_BASELINE,
        [stored("B001", "4.01 kWh/kWp/day"), stored("B001", "4.01 kWh/kWp/day")],
    )
    with pytest.raises(ValueError, match="appears twice"):
        cg.grade_evidence([path])


def test_rerun_batches_get_their_own_trial_numbers(tmp_path, campaign):
    rerun = evidence(
        tmp_path, "rerun.json", runner.MODE_BASELINE, [stored("B003", "Not available.")]
    )
    graded = cg.grade_evidence(campaign + [rerun])
    trials = [
        (r["evidence"], r["repeat"], r["trial"])
        for r in graded["runs"]
        if r["mode"] == runner.MODE_BASELINE and r["id"] == "B003"
    ]
    assert trials == [
        ("baseline", 1, 1),
        ("baseline", 2, 2),
        ("baseline", 3, 3),
        ("rerun", 1, 4),
    ]


def test_resumed_batch_is_renumbered_and_its_error_run_is_left_out(tmp_path):
    """Campaign 1, MCP batch B001-B069: stopped on an error, resumed in two files.

    The first file holds repeat 1 and the error row; resume 1 completes the
    failed question with all repeats; resume 2 holds repeats 2 and 3 of the
    questions before it, numbered 1 and 2 again.
    """
    good = "Fairfax: 4.01 kWh/kWp/day."
    decline = "That is not available: the data has no monthly PVOUT values."
    tools = [runner.AT_LOCATION]
    first = evidence(
        tmp_path,
        "RUN-mcp.json",
        runner.MODE_MCP,
        [
            stored("B001", good, 1, tools),
            stored("B003", None, 1, error="connection_error"),
        ],
    )
    resume1 = evidence(
        tmp_path,
        "RUN-mcp-resume1.json",
        runner.MODE_MCP,
        [stored("B003", decline, r) for r in (1, 2, 3)],
    )
    resume2 = evidence(
        tmp_path,
        "RUN-mcp-resume2.json",
        runner.MODE_MCP,
        [stored("B001", good, 1, tools), stored("B001", good, 2, tools)],
    )
    graded = cg.grade_evidence(
        [first, resume1, resume2], repeat_offsets={"RUN-mcp-resume2": 1}
    )
    runs = [(r["id"], r["evidence"], r["repeat"], r["trial"]) for r in graded["runs"]]
    assert runs == [
        ("B001", "RUN-mcp", 1, 1),
        ("B003", "RUN-mcp-resume1", 1, 1),
        ("B003", "RUN-mcp-resume1", 2, 2),
        ("B003", "RUN-mcp-resume1", 3, 3),
        ("B001", "RUN-mcp-resume2", 2, 2),
        ("B001", "RUN-mcp-resume2", 3, 3),
    ]
    assert graded["runs"][4]["run_key"] == "mcp:RUN-mcp-resume2:B001:r2"
    assert graded["superseded_error_runs"] == [
        {
            "run_key": "mcp:RUN-mcp:B003:r1",
            "mode": "mcp",
            "id": "B003",
            "repeat": 1,
            "error": "connection_error",
            "replaced_by": "mcp:RUN-mcp-resume1:B003:r1",
        }
    ]
    offsets = {i["label"]: i.get("repeat_offset") for i in graded["inputs"]}
    assert offsets == {"RUN-mcp": None, "RUN-mcp-resume1": None, "RUN-mcp-resume2": 1}
    summary = cg.results(graded)["summary"][runner.MODE_MCP]
    assert (summary["runs"], summary["errors_excluded"], summary["pass"]) == (6, 0, 6)
    once = cg.check(graded)[-1]
    assert once["criterion"].startswith("every question has each of its 3 repeats")
    assert once["met"]
    # without the offset, resume 2 would hide a missing repeat 3 of B001
    plain = cg.grade_evidence([first, resume1, resume2])
    once = cg.check(plain)[-1]
    assert not once["met"] and once["detail"] == ["mcp B001: repeats [1, 1, 2]"]


def test_error_run_stays_when_no_file_completed_it(campaign):
    graded = cg.grade_evidence(campaign)
    assert "superseded_error_runs" not in graded
    assert [r["id"] for r in graded["runs"] if r["verdict"] == "error"] == ["B003"]
    assert all("repeat_offset" not in i for i in graded["inputs"])
    assert cg.check(graded)[-1]["met"]


def test_repeat_offset_arguments_are_checked(tmp_path, campaign):
    assert cg.parse_repeat_offsets(["RUN-a=1", "dir/RUN-b.json=2"]) == {
        "RUN-a": 1,
        "RUN-b": 2,
    }
    for bad in ("RUN-a", "RUN-a=x", "=1", "RUN-a=-1"):
        with pytest.raises(ValueError, match="FILE=N"):
            cg.parse_repeat_offsets([bad])
    with pytest.raises(ValueError, match="not graded"):
        cg.grade_evidence(campaign, repeat_offsets={"other-file": 1})
    out = tmp_path / "graded.json"
    with pytest.raises(SystemExit):
        cg.main(
            [
                "grade",
                "--evidence",
                str(campaign[0]),
                "--repeat-offset",
                "nonsense",
                "--out",
                str(out),
            ]
        )
    assert not out.exists()


def test_regrade_matches_the_runner_on_the_live_dry_run():
    graded = cg.grade_evidence([DRY_RUN])
    stored_regrade = runner.regrade(json.loads(DRY_RUN.read_text(encoding="utf-8")))
    by_key = {(r["id"], r["repeat"]): r for r in stored_regrade["results"]}
    for run in graded["runs"]:
        ref = by_key[(run["id"], run["repeat"])]
        assert run["runner_answer"]["verdict"] == ref["answer"]["verdict"]
        assert run["tool_verdict"] == ref["tool"]["verdict"]
        for flag in ref["review_flags"]:
            assert flag in run["flags"]
        assert run["checklist"] is not None  # every dry-run question has one


def test_checklist_disagreement_and_pending_items_are_flagged():
    runs = {r["id"]: r for r in cg.grade_evidence([DRY_RUN])["runs"]}
    pending = runs["B260"]
    assert pending["checklist"]["verdict"] == "provisional_pass"
    assert cg.FLAG_PENDING in pending["flags"]
    assert pending["answer_verdict"] == "pass"
    for run in runs.values():
        disagree = run["answer_verdict"] != run["runner_answer"]["verdict"]
        assert (cg.FLAG_DISAGREE in run["flags"]) == disagree


def test_review_sheet_and_apply_review(campaign):
    graded = cg.grade_evidence(campaign)
    run = graded["runs"][0]
    run["flags"] = ["criterion_needs_human_review"]
    rows = cg.review_rows(graded)
    assert [r["run_key"] for r in rows] == [run["run_key"]]
    assert rows[0]["human_answer_verdict"] == "" and rows[0]["expected_answer"]

    rows[0].update(human_answer_verdict="pass", human_note="", reviewer="pshah")
    _, problems = cg.apply_review(graded, rows)
    assert problems and "note" in problems[0]
    assert graded["review"]["reviewed"] == 0

    rows[0].update(human_tool_verdict="pass", human_note="value right")
    _, problems = cg.apply_review(graded, rows)
    assert problems and "MCP mode" in problems[0]  # baseline has no tool check

    rows[0].update(human_tool_verdict="")
    _, problems = cg.apply_review(graded, rows)
    assert not problems
    assert run["verdict"] == "fail" and run["final"]["verdict"] == "pass"
    assert run["final"]["source"] == "human"
    assert graded["review"]["changed_by_review"] == [run["run_key"]]
    assert cg.check(graded)[1]["met"]


def synthetic(n_per_stratum=6):
    runs = []
    for cat in "ABCDEFGH":
        for diff in ("easy", "intermediate", "hard"):
            for k in range(n_per_stratum):
                for mode in (runner.MODE_BASELINE, runner.MODE_MCP):
                    qid = "%s-%s-%d" % (cat, diff, k % 3)
                    runs.append(
                        {
                            "run_key": "%s:%s:%d" % (mode, qid, k),
                            "id": qid,
                            "mode": mode,
                            "category": cat,
                            "difficulty": diff,
                            "verdict": "fail" if k % 4 == 0 else "pass",
                            "answer_verdict": "fail" if k % 4 == 0 else "pass",
                            "answer_graded_by": "runner",
                            "history": [],
                            "question": "q",
                            "earlier_response": "",
                            "final_response": "a",
                        }
                    )
    return {"runs": runs, "question_banks": []}


def test_blind_sample_is_stratified_seeded_and_blind():
    graded = synthetic()
    key = cg.blind_sample(graded, seed=172)
    assert key["size"] == max(30, -(-len(graded["runs"]) // 10))
    assert key == cg.blind_sample(graded, seed=172)
    assert key != cg.blind_sample(graded, seed=173)
    by_key = {r["run_key"]: r for r in graded["runs"]}
    picked = [by_key[s["run_key"]] for s in key["samples"]]
    assert len({r["run_key"] for r in picked}) == len(picked)
    cats = {}
    for r in picked:
        cats[r["category"]] = cats.get(r["category"], 0) + 1
    assert set(cats) == set("ABCDEFGH") and min(cats.values()) >= 3
    assert {(r["category"], r["difficulty"]) for r in picked} == {
        (c, d) for c in "ABCDEFGH" for d in ("easy", "intermediate", "hard")
    }
    rows = cg.sample_rows(graded, key, bank_rows={})
    hidden = {"mode", "tools_called", "auto_answer_verdict", "auto_verdict", "flags"}
    assert not hidden & set(rows[0])


def test_blind_sample_skips_error_runs_and_caps_at_available():
    graded = synthetic(1)
    graded["runs"][0]["verdict"] = "error"
    key = cg.blind_sample(graded, seed=1, minimum=1000)
    assert key["size"] == len(graded["runs"]) - 1


def test_agreement_against_the_automatic_answer_verdict():
    graded = synthetic()
    key = cg.blind_sample(graded, seed=5)
    by_key = {r["run_key"]: r for r in graded["runs"]}
    rows = cg.sample_rows(graded, key, bank_rows={})
    for n, row in enumerate(rows):
        auto = by_key[key["samples"][n]["run_key"]]["answer_verdict"]
        flip = n == 0
        row["human_verdict"] = ("fail" if auto == "pass" else "pass") if flip else auto
        row["reviewer"] = "reviewer"
    rows[-1]["human_verdict"] = ""
    report = cg.agreement(graded, rows, key)
    assert report["scored"] == len(rows) - 1
    assert report["unscored"] == [rows[-1]["sample_id"]]
    assert report["overall"]["exact_agreement"] == round(
        (len(rows) - 2) / float(len(rows) - 1), 3
    )
    assert len(report["disagreements"]) == 1
    assert report["meets_target"]
    assert not cg.check({"runs": []}, report)[2]["met"]  # 29 of 30 scored
    rows[-1]["human_verdict"] = "pass"
    assert cg.check({"runs": []}, cg.agreement(graded, rows, key))[2]["met"]


def test_sample_is_30_and_stratified_at_campaign_scale():
    """1,662 runs as in the frozen campaign (277 questions x 2 modes x 3)."""
    cats = "ABCDEFGH"
    levels = ("easy", "intermediate", "challenging")
    runs = []
    for q in range(277):
        for mode in ("baseline", "mcp"):
            for trial in (1, 2, 3):
                runs.append(
                    {
                        "run_key": "%s:B%03d:t%d" % (mode, q + 1, trial),
                        "id": "B%03d" % (q + 1),
                        "mode": mode,
                        "trial": trial,
                        "category": cats[q % 8],
                        "difficulty": levels[q % 3],
                        "verdict": "pass",
                    }
                )
    key = cg.blind_sample({"runs": runs}, seed=172)
    assert key["size"] == 30
    runs_by_key = {r["run_key"]: r for r in runs}
    picked = [runs_by_key[s["run_key"]] for s in key["samples"]]
    assert len({s["run_key"] for s in key["samples"]}) == 30
    by_cat = {}
    pairs = set()
    for s in picked:
        by_cat[s["category"]] = by_cat.get(s["category"], 0) + 1
        pairs.add((s["category"], s["difficulty"]))
    assert set(by_cat) == set(cats) and min(by_cat.values()) >= 3
    assert len(pairs) == 24
    bigger = cg.blind_sample({"runs": runs}, seed=172, fraction=0.1)
    assert bigger["size"] == 167


def test_review_sheet_groups_repeats_of_a_question(campaign):
    graded = cg.grade_evidence(campaign)
    for run in graded["runs"]:
        run["flags"] = ["criterion_needs_human_review"]
    rows = cg.review_rows(graded)
    order = [(r["question_id"], r["mode"] != "baseline", r["trial"]) for r in rows]
    assert order == sorted(order) and len(rows) == len(graded["runs"])


def test_sample_reports_pairs_the_evidence_cannot_reach():
    """Before sample: 102 questions x 2 modes, one run each; a pair that is in
    the bank but not in the sample is listed, the rest are still covered."""
    pairs = [(c, d) for c in "ABCDEFGH" for d in ("easy", "intermediate")]
    runs = []
    for q in range(102):
        cat, level = pairs[q % len(pairs)]
        if (cat, level) == ("B", "easy"):
            level = "intermediate"  # B/easy exists in the bank, not here
        for mode in ("baseline", "mcp"):
            runs.append(
                {
                    "run_key": "%s:B%03d:t1" % (mode, q + 1),
                    "id": "B%03d" % (q + 1),
                    "mode": mode,
                    "trial": 1,
                    "category": cat,
                    "difficulty": level,
                    "verdict": "pass",
                }
            )
    key = cg.blind_sample({"runs": runs}, seed=172, all_pairs=set(pairs))
    assert key["size"] == 30
    assert key["pairs_not_reachable"] == ["B/easy"]
    assert len(key["strata"]) == len(pairs) - 1


def test_table_marks_repeat_statistics_na_with_one_run():
    graded = cg.grade_evidence([DRY_RUN])  # one repeat per question
    md = cg.table_markdown(graded, cg.results(graded))
    assert "| Pass rate by repeat (spread) | n/a (one run per question) |" in md
    assert "| Same verdict in every repeat | n/a (one run per question) |" in md


def test_answers_cut_at_the_output_limit_are_marked(tmp_path):
    good = "Fairfax: 4.01 kWh/kWp/day."
    cut = stored("B028", "Fairfax: 4.0", 1)  # final answer cut
    cut["requests"] = [{"finish_reason": "stop"}, {"finish_reason": "length"}]
    earlier = stored("B028", good, 2)  # earlier turn cut, final answer complete
    earlier["requests"] = [{"finish_reason": "length"}, {"finish_reason": "stop"}]
    whole = stored("B028", good, 3)
    whole["requests"] = [{"finish_reason": "stop"}]
    old = stored("B029", good, 1)  # no requests recorded
    graded = cg.grade_evidence(
        [
            evidence(
                tmp_path,
                "baseline.json",
                runner.MODE_BASELINE,
                [cut, earlier, whole, old],
            )
        ]
    )
    by_repeat = {(r["id"], r["repeat"]): r for r in graded["runs"]}
    marks = {
        k: (r["output_limit_reached"], r["final_answer_cut"])
        for k, r in by_repeat.items()
    }
    assert marks == {
        ("B028", 1): (True, True),
        ("B028", 2): (True, False),
        ("B028", 3): (False, False),
        ("B029", 1): (False, False),
    }
    limit = graded["output_limit"]
    assert limit["finish_reason"] == "length"
    assert len(limit["runs"]) == 2 and len(limit["final_answer_cut"]) == 1
    for run in graded["runs"]:  # put every run on the sheet to see the column
        run["flags"] = run["flags"] or ["test"]
    labels = {
        (row["question_id"], row["trial"]): row["output_limit_reached"]
        for row in cg.review_rows(graded)
    }
    assert sorted(labels.values()) == ["", "", "earlier turn", "final answer"]
    table = cg.table_markdown(graded, cg.results(graded))
    assert "response cut at the output-token limit" in table
    assert "(`finish_reason` `length`): 2; baseline: B028." in table
    assert "1 had only an earlier turn cut" in table
    assert "In 1 runs the final answer itself was cut" in table
    passes, scored = cg._passes_without(
        graded["runs"], "baseline", set(limit["final_answer_cut"])
    )
    assert scored == 3
    assert "baseline %d of 3." % passes in table
