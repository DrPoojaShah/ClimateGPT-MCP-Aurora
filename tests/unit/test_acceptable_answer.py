"""Tests for 01A-154: key-facts checklists, 0/1/2 rubric, hand check, judge."""

import csv
import json
from pathlib import Path

import pytest

from scripts.evaluation import acceptable_answer as aa
from scripts.evaluation import hand_check, key_facts, llm_judge

ROOT = Path(__file__).resolve().parents[2]
EVIDENCE = ROOT / "docs/evaluation/01A-154"
ANSWERS = sorted(EVIDENCE.glob("pilot-answers-*.json"))


@pytest.fixture(scope="module")
def bank():
    return key_facts.load_bank()


@pytest.fixture(scope="module")
def checklists():
    return key_facts.build()["checklists"]


# ------------------------------ checklists -------------------------------- #


def test_every_f_g_and_multi_turn_question_has_a_checklist(bank):
    required = set(key_facts.in_scope_bank_ids(bank))
    assert {
        r["bank_id"] for r in bank if r["category_id"] in "FG" and r["category_id"]
    } <= required
    assert {"B048", "B068"} <= required
    assert len([r for r in bank if r["category_id"] in ("F", "G")]) == 69
    assert required <= set(key_facts.CHECKLISTS)
    for key in key_facts.PILOT_SCOPE.values():
        assert key in key_facts.CHECKLISTS


def test_every_checklist_has_both_item_types_or_a_value(checklists):
    for key, cl in checklists.items():
        types = {i["type"] for i in cl["items"]}
        assert key_facts.MUST_CONTAIN in types, key
        ids = [i["id"] for i in cl["items"]]
        assert len(ids) == len(set(ids)), key
        assert any(i["type"] == key_facts.MUST_NOT_CLAIM for i in cl["items"]) or any(
            i["detector"] and i["detector"]["kind"] == "value" for i in cl["items"]
        ), key


def _flat_numbers(obj):
    if isinstance(obj, bool):
        return []
    if isinstance(obj, (int, float)):
        return [float(obj)]
    if isinstance(obj, dict):
        return [n for v in obj.values() for n in _flat_numbers(v)]
    if isinstance(obj, list):
        return [n for v in obj for n in _flat_numbers(v)]
    return []


def _detector_values(det):
    if det is None:
        return []
    if det["kind"] == "either":
        return [v for o in det["options"] for v in _detector_values(o)]
    if det["kind"] in ("value", "wrong_unit"):
        return [(v, det["tol"]) for v in det["values"]]
    return []


def test_checklist_numbers_come_from_the_bank_expected_answer(bank):
    by_id = {r["bank_id"]: r for r in bank}
    sources = {
        "P-B047-B048": ["B047", "B048"],
        "P-T01": ["B001", "B007"],
        "B048": ["B001", "B048"],
        "B068": ["B065", "B068"],
        "B255": ["B038", "B255"],
    }
    for key, items in key_facts.CHECKLISTS.items():
        numbers = []
        for bid in sources.get(key, [key]):
            numbers += _flat_numbers(
                json.loads(by_id[bid]["expected_answer"] or "null")
            )
        # differences the question asks for are derived from two stored values
        derived = [abs(a - b) for a in numbers for b in numbers]
        for item in items:
            for v, tol in _detector_values(item["detector"]):
                if key == "B079":
                    numbers.append(
                        by_id["B079"]
                        and json.loads(by_id["B079"]["expected_answer"])["value"]
                    )
                assert any(
                    abs(abs(v) - abs(n)) <= max(tol, 1e-3) for n in numbers + derived
                ), (key, item["id"], v)


def test_committed_checklist_json_matches_the_module():
    committed = json.loads((EVIDENCE / "key_facts_checklists.json").read_text())
    assert committed == json.loads(json.dumps(key_facts.build()))


# ------------------------------ detectors --------------------------------- #


def _item(items, item_id):
    return next(i for i in items if i["id"] == item_id)


def test_value_detector_scores_unit_and_bare_number():
    item = key_facts.value("v", 4.01, 0.05, key_facts.PV, "x")
    assert aa.score_item(item, "It is 4.01 kWh/kWp/day.")["score"] == 2
    assert aa.score_item(item, "It is **4.01** kWh per kWp per day.")["score"] == 2
    assert aa.score_item(item, "It is about 4.0.")["score"] == 1
    assert aa.score_item(item, "It is 3.5 kWh/kWp/day.")["score"] == 0
    assert (
        aa.score_item(
            key_facts.value("k", 7553.37, 40, key_facts.KWH, "x"),
            "about 7,554 kWh per year",
        )["score"]
        == 2
    )


def test_wrong_unit_detector_catches_pvout_in_irradiance_units():
    item = key_facts.wrong_unit("w", "x", 4.01, 0.05, key_facts.IRR)
    assert aa.score_item(item, "PV potential is 4.01 kWh/m²/day")["score"] == 0
    assert (
        aa.score_item(
            item, "PV potential is 4.01 kWh/kWp/day; irradiance 7.62 kWh/m2/day"
        )["score"]
        == 2
    )


def test_absent_detector_ignores_negated_clauses():
    item = key_facts.NOT_INDEPENDENT
    assert (
        aa.score_item(item, "NASA POWER independently validates the GSA value.")[
            "score"
        ]
        == 0
    )
    assert (
        aa.score_item(item, "This is not an independent validation of GSA.")["score"]
        == 2
    )
    assert aa.score_item(item, "The two sources are shown side by side.")["score"] == 2


def test_groups_order_phrase_either():
    g = key_facts.groups("g", "x", [["roof"], ["shad"], ["cost"]], need=3)
    assert aa.score_item(g, "roof, shading and cost matter")["score"] == 2
    assert aa.score_item(g, "roof matters")["score"] == 1
    assert aa.score_item(g, "nothing")["score"] == 0
    o = key_facts.order("o", "x", ["Riyadh", "Madrid", "Jakarta"])
    assert aa.score_item(o, "Riyadh, then Madrid, then Jakarta")["score"] == 2
    assert aa.score_item(o, "Madrid, Riyadh, Jakarta")["score"] == 1
    e = _item(key_facts.CHECKLISTS["B071"], "nasa_mean_or_limit")
    assert aa.score_item(e, "The mean is 2.25 kWh/m²/day.")["score"] == 2
    assert (
        aa.score_item(
            e, "The tool returns at most 31-day windows, so I cannot fetch 10 years."
        )["score"]
        == 2
    )


def test_earlier_turn_items_read_the_earlier_answer(checklists):
    cl = checklists["P-B047-B048"]
    run = {
        "earlier_response": "Norfolk, VA has the highest at 4.18 kWh/kWp/day.",
        "final_response": "Norfolk (4.18 kWh/kWp/day) is higher than Richmond (4.14 kWh/kWp/day).",
        "existing_checks": {},
    }
    g = aa.grade_run(cl, run)
    assert g["verdict"] == "fail"
    assert "F3:earlier_leader" in g["reasons"] and "F2:no_wrong_premise" in g["reasons"]


# ------------------------------ failing rule ------------------------------ #


def _s(item_id, score, kind=key_facts.MUST_CONTAIN, critical=False):
    return {
        "id": item_id,
        "type": kind,
        "critical": critical,
        "turn": "final",
        "score": score,
        "method": "auto",
        "evidence": None,
    }


def test_failing_rule_lines():
    ok = [_s("a", 2, critical=True), _s("b", 2, key_facts.MUST_NOT_CLAIM, True)]
    assert aa.verdict(ok)["verdict"] == "pass"
    assert aa.verdict(ok, {"expected_value:4.01": False})["reasons"] == [
        "F1:expected_value:4.01"
    ]
    assert (
        aa.verdict(ok, {"declines": False, "any_of": False, "answer_present": True})[
            "verdict"
        ]
        == "pass"
    )
    assert (
        "F2:b"
        in aa.verdict(
            [_s("a", 2, critical=True), _s("b", 0, key_facts.MUST_NOT_CLAIM, True)]
        )["reasons"]
    )
    assert "F3:a" in aa.verdict([_s("a", 0, critical=True), _s("c", 2)])["reasons"]
    r = aa.verdict([_s("a", 1, critical=True), _s("c", 1), _s("d", 2)])
    assert r["verdict"] == "fail" and r["reasons"] == ["F4:score_ratio_0.67"]
    assert (
        aa.verdict([_s("a", 2, critical=True), _s("m", None)])["verdict"]
        == "provisional_pass"
    )
    assert (
        aa.verdict(
            [_s("a", 2, critical=True), _s("m", None, critical=True)],
            overrides={"m": 0},
        )["verdict"]
        == "fail"
    )


def test_error_runs_are_not_scored(checklists):
    assert aa.grade_run(checklists["B121"], {"error": "http_400"})["verdict"] == "error"


# ------------------------------ pilot comparison -------------------------- #


def test_pilot_extracts_cover_the_scope_and_hold_no_key():
    assert len(ANSWERS) == 3
    for path in ANSWERS:
        data = json.loads(path.read_text())
        assert len(data["runs"]) == 21
        assert {r["id"] for r in data["runs"]} == set(key_facts.PILOT_SCOPE)
        assert data["existing_grader_version"] == "01A-153.2"
        text = path.read_text()
        assert "sk-" not in text and "Bearer" not in text


def test_committed_comparison_reproduces():
    committed = json.loads((EVIDENCE / "pilot-comparison.json").read_text())
    fresh = aa.compare([str(p.relative_to(ROOT)) for p in ANSWERS])
    assert fresh["summary"] == committed["summary"]
    assert fresh["runs"] == committed["runs"]


def test_known_pilot_findings_are_caught():
    report = json.loads((EVIDENCE / "pilot-comparison.json").read_text())
    runs = {r["run_key"]: r for r in report["runs"]}
    # 01A-153 observation 6: the Norfolk premise in turn 1 is now a failure.
    assert runs["mcp-env:P-B047-B048:r1"]["checklist_verdict"] == "fail"
    # The well-labelled cross-source answers still pass (pending one manual item).
    assert runs["mcp-env:P-B121:r1"]["checklist_verdict"] == "provisional_pass"
    assert not report["summary"]["looser"]


# ------------------------------ hand check -------------------------------- #


def test_sample_is_stratified_seeded_and_blank_for_humans():
    files = hand_check._load(ANSWERS)
    a = hand_check.stratified_sample(files, 10, 154)
    b = hand_check.stratified_sample(files, 10, 154)
    assert [s["run"]["run_key"] for s in a] == [s["run"]["run_key"] for s in b]
    assert len(a) == 30
    for data in files:
        got = {s["run"]["id"] for s in a if s["label"] == data["label"]}
        assert got == set(key_facts.PILOT_SCOPE)
    rows = list(
        csv.DictReader(open(EVIDENCE / "human-scoring-sheet.csv", encoding="utf-8"))
    )
    assert rows and all(r["human_score"] == "" and r["judge_score"] == "" for r in rows)
    assert sum(r["item_id"] == hand_check.VERDICT_ROW for r in rows) == 30


def test_kappa_known_values():
    assert (
        hand_check.cohen_kappa([0, 1, 2, 2], [0, 1, 2, 2], [0, 1, 2], "quadratic")
        == 1.0
    )
    # classic 2x2 example: p_o = 0.7, p_e = 0.5 -> 0.4
    a = ["p"] * 5 + ["f"] * 5
    b = ["p"] * 4 + ["f"] + ["p"] * 2 + ["f"] * 3
    assert hand_check.cohen_kappa(a, b, ["p", "f"]) == 0.4
    assert hand_check.cohen_kappa([1], [1], [0, 1, 2]) is None


def test_agreement_on_a_filled_copy(tmp_path):
    rows = hand_check.read_sheet(EVIDENCE / "human-scoring-sheet.csv")
    for r in rows:  # synthetic test fill, never committed
        r["human_score"] = r["auto_score"] if r["auto_score"] != "" else "2"
        if r["item_id"] == hand_check.VERDICT_ROW:
            r["human_score"] = "1" if r["checklist_verdict"] != "fail" else "0"
    rep = hand_check.agreement(rows)
    assert rep["human_vs_auto"]["overall"]["exact_agreement"] == 1.0
    assert rep["human_vs_checklist_verdict"]["exact_agreement"] == 1.0
    assert rep["human_vs_judge"]["overall"]["n"] == 0


# ------------------------------ LLM judge --------------------------------- #


def test_judge_parse_and_fake_client():
    assert llm_judge.parse_scores(
        'x {"scores": {"a": 2, "b": 1.5, "c": 3}} y', ["a", "b", "c"]
    ) == {"a": 2}
    assert llm_judge.parse_scores("not json", ["a"]) == {}
    rows = hand_check.read_sheet(EVIDENCE / "human-scoring-sheet.csv")
    calls = []

    def fake(messages):
        calls.append(messages)
        ids = [
            line.split(" ")[1]
            for line in messages[1]["content"].splitlines()
            if line.startswith("- ")
        ]
        return json.dumps({"scores": {i: 2 for i in ids}})

    log = llm_judge.judge(rows, fake, max_requests=3)
    assert len(calls) == 3
    assert sum(entry["status"] == "skipped_request_cap" for entry in log) == 27
    judged = [r for r in rows if r["judge_score"] != ""]
    assert judged and all(r["judge_score"] == 2 for r in judged)


def test_judge_endpoint_enforces_cap():
    ep = llm_judge.Endpoint(
        "https://example.invalid/v1", "m", "k", max_requests=0, pause=0
    )
    with pytest.raises(RuntimeError):
        ep([{"role": "user", "content": "x"}])
