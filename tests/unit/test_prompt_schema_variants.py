"""Prompt and schema variants: offline replay and comparison (draft card).

No model request and no network: the replay uses the in-process MCP server
with the GSA snapshot and a character-count "tokenizer"; the comparison reads
evidence built here.
"""

import csv
import json
import subprocess

import pytest

from scripts.evaluation import prompt_schema_variants as psv
from scripts.evaluation import relative_dates as rd
from scripts.integration import climategpt_mcp_nl as runner
from src.mcp import model_facing

AT_LOCATION = runner.AT_LOCATION
SCRIPT = psv.ROOT / "scripts/evaluation/run_prompt_schema_variants.sh"


# --------------------------------------------------------------------------- #
# The variants
# --------------------------------------------------------------------------- #


def test_each_single_variant_changes_exactly_one_setting():
    control = psv.VARIANTS[psv.CONTROL]
    fields = (
        "prompt_version",
        "prompt_date",
        "descriptions",
        "qualifications",
        "result_format",
    )
    changed = {}
    for variant in psv.SINGLE[1:]:
        differs = [f for f in fields if getattr(variant, f) != getattr(control, f)]
        assert len(differs) == 1, variant.name
        changed[variant.name] = differs[0]
    assert changed == {
        "date": "prompt_date",
        "wording": "prompt_version",
        "qualifications": "qualifications",
        "schema": "descriptions",
        "results": "result_format",
    }
    assert control.prompts("2026-11-10") == runner.SYSTEM_PROMPTS
    assert model_facing.settings(control.server_env()).frozen
    everything = psv.VARIANTS["all"]
    assert all(getattr(everything, f) != getattr(control, f) for f in fields)
    # Each cumulative step adds one change to the step before it.
    previous = control
    for variant in psv.CUMULATIVE:
        added = [f for f in fields if getattr(variant, f) != getattr(previous, f)]
        assert len(added) == 1, variant.name
        previous = variant


def test_variant_settings_are_valid_runner_and_server_settings(capsys):
    for variant in psv.VARIANTS.values():
        _, args = runner.parse_args(["--out", "x.json"] + variant.runner_args())
        assert args.system_prompt_version == variant.prompt_version
        assert args.system_prompt_date == variant.prompt_date
        assert model_facing.settings(variant.server_env()).as_config() == (
            variant.server_env()
        )
        assert set(variant.server_env()) <= set(runner.SERVER_ENV_PASSTHROUGH)
    assert psv.main(["env", "all"]) == 0
    assert "export TEAM_AURORA_RESULT_FORMAT=compact-v1" in capsys.readouterr().out
    assert psv.main(["args", "date"]) == 0
    assert capsys.readouterr().out.split() == [
        "--system-prompt-version",
        "frozen",
        "--system-prompt-date",
        "run",
        "--record-variant-settings",
    ]


def test_run_script_uses_the_live_variants_and_refuses_without_approval():
    printed = subprocess.run(
        ["bash", str(SCRIPT), "--print-variants"], capture_output=True, text=True
    )
    assert printed.stdout.split() == psv.LIVE
    for env in ({}, {"CAMPAIGN_2_COMPLETE": "yes"}, {"CAMPAIGN_1_COMPLETE": "yes"}):
        refused = subprocess.run(
            ["bash", str(SCRIPT)],
            capture_output=True,
            text=True,
            env={"PATH": "/usr/bin:/bin", "HOME": "/nonexistent", **env},
        )
        assert refused.returncode == 2
        assert "PREFLIGHT FAILED" in refused.stderr
    text = SCRIPT.read_text()
    # The key is loaded only after every check has passed.
    assert text.index("LIVE_COMPARISON_APPROVED_BY_MATT:-") < text.index(
        "/etc/team-aurora/.env"
    )
    assert "--mode mcp" in text and "relative_dates" in text
    # The relative bank and the run must be for the same UTC date, and the
    # comparison is told which questions and repeats were intended.
    assert '--expect-run-date "$today"' in text
    # One bank and one date for the relative runs of every variant.
    assert text.count("scripts.evaluation.relative_dates") == 1
    assert text.index("relative_dates --run-date") < text.index(
        'run "$variant" relative'
    )
    assert '--ids-file "$IDS_FILE" --repeats "$REPEATS"' in text


# --------------------------------------------------------------------------- #
# Offline token replay
# --------------------------------------------------------------------------- #


def words(text):
    """A stand-in tokenizer: one token per character."""
    return len(text)


def render(messages, tools, strip_additional_properties=True):
    return " ".join(
        [json.dumps(tool) for tool in tools or ()]
        + [m.get("content") or json.dumps(m.get("tool_calls")) for m in messages]
    )


def steps_file():
    """A stored run of one question: a tool call, its result, the answer."""
    call = {
        "id": "call_1",
        "type": "function",
        "function": {
            "name": AT_LOCATION,
            "arguments": json.dumps({"place": "Fairfax, VA (GMU)"}),
        },
    }
    messages = [
        {"role": "system", "content": runner.SYSTEM_PROMPT},
        {"role": "user", "content": "PV potential in Fairfax?"},
        {"role": "assistant", "content": None, "tool_calls": [call]},
        {"role": "tool", "tool_call_id": "call_1", "content": '{"stored":"result"}'},
        {"role": "assistant", "content": "About 4.01 kWh/kWp/day."},
    ]
    rounds = [
        {"round": 1, "tokens": {"prompt_tokens": 111}},
        {"round": 2, "tokens": {"prompt_tokens": 222}},
    ]
    return {
        "run": {"started_at": "2026-11-03T17:36:23+00:00"},
        "records": [
            {
                "question_id": "B001",
                "repeat": 1,
                "context": {"messages": messages},
                "step_5_tool_selection": {"rounds": rounds},
            }
        ],
    }


@pytest.fixture(scope="module")
def replayed():
    for name in model_facing.ENVIRONMENT:
        assert name not in __import__("os").environ
    return psv.replay(steps_file(), words, render, "2026-11-03")


def test_replay_rebuilds_every_stored_request_under_every_variant(replayed):
    first, second = replayed["requests"]
    assert (first["round"], first["tool_results"]) == (1, 0)
    assert (second["round"], second["tool_results"]) == (2, 1)
    assert (first["stored_prompt_tokens"], second["stored_prompt_tokens"]) == (111, 222)
    assert set(first["tokens"]) == set(psv.VARIANTS)
    # One tool call, executed once per distinct server setting, not per variant.
    settings = {json.dumps(v.server_env()) for v in psv.VARIANTS.values()}
    assert replayed["tool_calls_executed_locally"] == len(settings)
    # The environment is restored after the replay.
    assert model_facing.settings().frozen


def test_replay_measures_each_step_before_and_after(replayed):
    summary = replayed["variants"]
    frozen = summary["frozen"]
    assert frozen["requests"] == 2 and frozen["vs_frozen"]["total"] == 0
    part = {name: entry["median_by_component"] for name, entry in summary.items()}

    # date and wording change only the system prompt.
    for name in ("date", "wording"):
        assert part[name]["system_prompt"] > part["frozen"]["system_prompt"]
        assert part[name]["tool_schemas"] == part["frozen"]["tool_schemas"]
    date_words = words(runner.PROMPT_DATE_SENTENCE % "2026-11-03")
    assert summary["date"]["vs_frozen"]["total"] == 2 * date_words

    # Short schemas: fewer schema tokens in every request, results unchanged.
    assert part["schema"]["tool_schemas"] < part["frozen"]["tool_schemas"]
    assert summary["schema"]["vs_frozen"]["requests_lower"] == 2

    def result_tokens(name):
        return summary[name]["requests_with_tool_results"]["median_tool_result_tokens"]

    assert result_tokens("schema") == result_tokens("frozen")
    # Moving the qualifications: smaller result, longer descriptions.
    assert result_tokens("qualifications") < result_tokens("frozen")
    assert part["qualifications"]["tool_schemas"] > part["frozen"]["tool_schemas"]
    # Compact results: smaller result.
    assert result_tokens("results") < result_tokens("frozen")
    assert result_tokens("all") < result_tokens("results")
    # The cumulative steps end at "all".
    assert summary["step-1-date"]["total"] == summary["date"]["total"]
    assert summary["step-2-wording"]["total"] > summary["step-1-date"]["total"]


def test_replay_writes_the_table_the_requests_and_the_settings(replayed, tmp_path):
    settings = {
        "steps": "steps.json",
        "run_date": "2026-11-03",
        "nasa_power_dataset_version": None,
        "host": "test",
        "model_requests_sent": 0,
    }
    psv.write_replay(tmp_path, replayed, settings)
    with (tmp_path / "token-replay-requests.csv").open() as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == 2 and set(psv.VARIANTS) <= set(rows[0])
    assert int(rows[1]["frozen"]) == replayed["requests"][1]["tokens"]["frozen"]
    saved = json.loads((tmp_path / "token-replay.json").read_text())
    assert saved["settings"]["model_requests_sent"] == 0
    assert "requests" not in saved and set(saved["variants"]) == set(psv.VARIANTS)
    table = (tmp_path / "token-replay.md").read_text()
    assert "No model request was sent" in table
    for name in psv.VARIANTS:
        assert "| `%s` |" % name in table


def test_replay_refuses_unpinned_tokenizer_files(tmp_path):
    fake = tmp_path / "tokenizer.json"
    fake.write_text("{}")
    with pytest.raises(SystemExit, match="not the pinned file"):
        psv.main(
            [
                "replay",
                "--tokenizer",
                str(fake),
                "--chat-template",
                str(fake),
                "--out",
                str(tmp_path / "out"),
            ]
        )


# --------------------------------------------------------------------------- #
# Comparison of live runs (evidence built here; nothing is sent)
# --------------------------------------------------------------------------- #

WINDOW = {
    "place": "Fairfax, VA (GMU)",
    "parameters": ["air_temperature_mean"],
    "start_date": "2026-10-01",
    "end_date": "2026-10-31",
}


def run_record(question, repeat, passed, tokens, calls=(), error=False):
    verdict = "error" if error else ("pass" if passed else "fail")
    return {
        "id": question,
        "repeat": repeat,
        "verdict": verdict,
        "answer": {"verdict": verdict},
        "tool": {"verdict": "error" if error else "pass"},
        # An endpoint error has no usage.
        "requests": [
            {"latency_seconds": 2.0}
            | (
                {"outcome": "http_error"}
                if error
                else {"usage": {"prompt_tokens": tokens, "completion_tokens": 50}}
            )
        ],
        "tool_calls": [
            {"name": rd.DAILY_TOOL, "arguments": a, "duration_seconds": 0.5}
            for a in calls
        ],
    }


NASA_VERSION = "nasa-power-daily-test"


def evidence(variant, records, run_date="2026-11-20"):
    chosen = psv.VARIANTS[variant]
    return {
        "config": {
            "mode": "mcp",
            "commit": "abcdef1234567",
            "started_at": "2026-11-20T10:00:00+00:00",
            "finished_at": "2026-11-20T10:10:00+00:00",
            "run_date_utc": run_date,
            "nasa_power_dataset_version": NASA_VERSION,
            "system_prompt_version": chosen.prompt_version,
            "system_prompt_date": chosen.prompt_date,
            "system_prompt": chosen.prompts(run_date)["mcp"],
            "mcp_server_settings": {
                name: value + (" (default)" if variant == "frozen" else "")
                for name, value in chosen.server_env().items()
            },
        },
        "results": records,
    }


def write_runs(folder, runs):
    for name, (bank, relative) in runs.items():
        (folder / f"{name}--batch1.json").write_text(json.dumps(bank))
        (folder / f"{name}--batch1-steps.json").write_text("{}")
        if relative:
            (folder / f"{name}--relative.json").write_text(json.dumps(relative))


def three(question, passes, tokens, **kwargs):
    return [run_record(question, n + 1, n < passes, tokens, **kwargs) for n in range(3)]


RELATIVE_IDS = ["R%03d" % n for n in range(1, 10)]


def nine(passes, tokens, calls):
    """Three runs of each of the nine relative-date questions."""
    return [
        record
        for question in RELATIVE_IDS
        for record in three(question, passes, tokens, calls=calls)
    ]


@pytest.fixture
def runs(tmp_path):
    wrong = {**WINDOW, "start_date": "2024-10-01", "end_date": "2024-10-31"}
    write_runs(
        tmp_path,
        {
            "frozen": (
                evidence("frozen", three("B001", 3, 5000) + three("B002", 1, 5200)),
                evidence("frozen", nine(0, 5100, [wrong])),
            ),
            # Fixes the relative-date question, breaks nothing.
            "date": (
                evidence("date", three("B001", 3, 5018) + three("B002", 1, 5218)),
                evidence("date", nine(3, 5118, [WINDOW])),
            ),
            # Fewer tokens, but B001 now fails: a negative result.
            "schema": (
                evidence("schema", three("B001", 1, 3900) + three("B002", 1, 4100)),
                evidence("schema", nine(0, 4000, [wrong])),
            ),
            # Fewer tokens, no change in quality.
            "results": (
                evidence("results", three("B001", 3, 4800) + three("B002", 1, 5000)),
                evidence("results", nine(0, 4900, [wrong])),
            ),
            # No effect at all.
            "wording": (
                evidence(
                    "wording",
                    three("B001", 3, 5027)
                    + three("B002", 1, 5227)
                    + [run_record("B002", 4, False, 0, error=True)],
                ),
                # The right answer about the wrong month is not a pass.
                evidence("wording", nine(3, 5127, [wrong])),
            ),
        },
    )
    return tmp_path


def bank_rows(run_date="2026-11-20", window=WINDOW, version=NASA_VERSION):
    """A resolved bank: here every question has the same expected window."""
    return [
        {
            "bank_id": question,
            "run_date_utc": run_date,
            # As in a real bank: only the answered questions carry the version.
            "answer_data_version": version if question == "R004" else "",
            "resolved_windows": json.dumps(
                [
                    {
                        "tool": rd.DAILY_TOOL,
                        "place": window["place"],
                        "parameter": "air_temperature_mean",
                        "start_date": window["start_date"],
                        "end_date": window["end_date"],
                    }
                ]
            ),
        }
        for question in RELATIVE_IDS
    ]


def ids_file(folder, ids=("B001", "B002")):
    path = folder / "ids.txt"
    path.write_text("\n".join(ids) + "\n")
    return ["--ids-file", str(path), "--repeats", "3"]


def write_bank(folder, rows, name="relative-date-bank-frozen-2026-11-20.csv"):
    with (folder / name).open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def test_compare_reports_tokens_passes_runtime_and_both_directions(runs):
    result = psv.compare(
        psv.load_runs(runs),
        [bank_rows()],
        today="2026-11-21",
        expected_ids=["B001", "B002"],
        repeats=3,
    )
    assert result["settings_problems"] == [] == result["not_comparable"]
    table = result["variants"]
    frozen = table["frozen"]["benchmark"]
    assert (frozen["runs"], frozen["answer_pass"], frozen["overall_pass"]) == (6, 4, 4)
    assert frozen["prompt_tokens_median_per_request"] == 5100
    assert frozen["model_seconds"] == 12.0 and frozen["wall_seconds"] == 600.0
    assert frozen["model_seconds_per_run"] == 2.0

    date = table["date"]["vs_frozen"]
    assert (date["fail_to_pass"], date["pass_to_fail"]) == (RELATIVE_IDS, [])
    assert date["prompt_tokens_median_per_request"] == 18
    assert date["suggested_decision"].startswith("keep")
    relative = table["date"]["relative_date_questions"]
    assert relative["date_resolution"]["runs_with_the_expected_dates"] == 27
    assert table["frozen"]["relative_date_questions"]["date_resolution"] == {
        "runs_scored": 27,
        "runs_with_the_expected_dates": 0,
        "runs_not_scored_no_bank_for_their_run_date": 0,
    }

    # Negative results are reported, not dropped.
    schema = table["schema"]["vs_frozen"]
    assert schema["pass_to_fail"] == ["B001"] and schema["answer_pass"] == -2
    assert schema["prompt_tokens_median_per_request"] == -1100
    assert schema["suggested_decision"].startswith("revert")
    assert "fewer prompt tokens" in table["results"]["vs_frozen"]["suggested_decision"]
    wording = table["wording"]
    assert wording["benchmark"]["errors"] == 1  # an error run is not a failure
    assert wording["vs_frozen"]["suggested_decision"].startswith("negative result")
    # Its relative-date answers were graded "pass" but asked for the wrong
    # month, so they are not a fail-to-pass.
    assert wording["relative_date_questions"]["answer_pass"] == 27
    assert wording["vs_frozen"]["fail_to_pass"] == []
    # The reported overall pass applies the date requirement too; the
    # grader's own count stays visible beside it.
    assert wording["relative_date_questions"]["overall_pass"] == 0
    assert wording["relative_date_questions"]["overall_pass_by_grader_alone"] == 27
    assert relative["overall_pass"] == relative["overall_pass_by_grader_alone"] == 27


def test_compare_writes_change_log_rows_in_the_format_of_this_cards_log(runs, tmp_path):
    out = tmp_path / "comparison"
    write_bank(runs, bank_rows())
    code = psv.main(
        ["compare", "--runs", str(runs), "--out", str(out)] + ids_file(tmp_path)
    )
    assert code == 0
    with psv.CHANGELOG.open(newline="") as handle:
        header = csv.DictReader(handle).fieldnames
    with (out / "changelog-rows.csv").open(newline="") as handle:
        reader = csv.DictReader(handle)
        assert reader.fieldnames == header == psv.CHANGELOG_FIELDS
        rows = {row["version"]: row for row in reader}
    assert set(rows) == {
        "01A-229-v2.1-date",
        "01A-229-v2.2-prompt-wording",
        "01A-229-v2.4-short-schemas",
        "01A-229-v2.5-compact-results",
    }
    assert "NOT COMPARABLE" not in (out / "comparison.md").read_text()
    assert rows["01A-229-v2.1-date"]["fail_to_pass"] == "9"
    assert rows["01A-229-v2.4-short-schemas"]["pass_to_fail"] == "1"
    assert rows["01A-229-v2.4-short-schemas"]["decision"].startswith("revert")
    assert rows["01A-229-v2.1-date"]["commit"] == "abcdef1"
    report = (out / "comparison.md").read_text()
    assert "| `schema` |" in report and "Pass to fail: B001" in report
    assert json.loads((out / "comparison.json").read_text())["changelog_rows"]


def test_compare_rejects_a_run_made_with_the_wrong_settings(runs):
    mislabelled = evidence("frozen", three("B001", 3, 5000))
    (runs / "all--batch1.json").write_text(json.dumps(mislabelled))
    problems = psv.compare(psv.load_runs(runs))["settings_problems"]
    assert any("all--batch1.json: system_prompt_date" in p for p in problems)
    assert any(model_facing.RESULT_FORMAT_ENV in p for p in problems)
    (runs / "typo--batch1.json").write_text("{}")
    with pytest.raises(ValueError, match="unknown variant"):
        psv.load_runs(runs)


def test_each_relative_run_is_scored_against_the_bank_of_its_own_date():
    # The run crossed midnight: the later variant has other expected dates.
    november = {**WINDOW, "start_date": "2026-11-01", "end_date": "2026-11-30"}
    banks = [bank_rows(), bank_rows("2026-12-01", november)]
    early = evidence("date", three("R001", 3, 5118, calls=[WINDOW]))
    late = evidence("date", three("R001", 3, 5118, calls=[november]), "2026-12-01")
    stale = evidence("date", three("R001", 3, 5118, calls=[WINDOW]), "2026-12-01")
    assert psv.score_dates([early, late], banks) == {
        "runs_scored": 6,
        "runs_with_the_expected_dates": 6,
        "runs_not_scored_no_bank_for_their_run_date": 0,
    }
    # October dates on a 1 December run are the wrong dates.
    assert psv.score_dates([stale], banks)["runs_with_the_expected_dates"] == 0
    assert psv.question_passes([stale]) == {"R001": False}
    assert psv.question_passes([late]) == {"R001": True}


def test_a_relative_run_without_a_bank_for_its_date_gives_no_decision(runs):
    result = psv.compare(psv.load_runs(runs), [bank_rows("2026-11-19")])
    assert any("no resolved bank" in p for p in result["not_comparable"])
    date = result["variants"]["date"]["vs_frozen"]
    assert date["comparable"] is False
    assert date["suggested_decision"].startswith("no decision")


def test_a_variant_that_misses_questions_or_runs_gets_no_decision(runs, tmp_path):
    # "results" lost B001 (a control pass) and one graded run of B002.
    partial = evidence("results", three("B002", 1, 5000)[:2])
    (runs / "results--batch1.json").write_text(json.dumps(partial))
    write_bank(runs, bank_rows())
    result = psv.compare(psv.load_runs(runs), psv.load_banks(runs))
    versus = result["variants"]["results"]["vs_frozen"]
    assert versus["comparable"] is False and versus["pass_to_fail"] == []
    assert versus["suggested_decision"].startswith("no decision: not comparable")
    assert "results: questions not run: B001" in result["not_comparable"]
    assert any("B002 2 vs 3" in p for p in result["not_comparable"])
    row = next(
        r
        for r in result["changelog_rows"]
        if r["version"] == "01A-229-v2.5-compact-results"
    )
    assert row["fail_to_pass"] == row["pass_to_fail"] == ""
    assert row["decision"].startswith("no decision")
    # The other variants are still compared, and the command reports failure.
    assert result["variants"]["date"]["vs_frozen"]["comparable"] is True
    out = tmp_path / "out"
    argv = ["compare", "--runs", str(runs), "--out", str(out)] + ids_file(tmp_path)
    assert psv.main(argv) == 1
    assert "NOT COMPARABLE" in (out / "comparison.md").read_text()


def decisions(result):
    return {
        name: entry["vs_frozen"]["suggested_decision"]
        for name, entry in result["variants"].items()
        if "vs_frozen" in entry
    }


def test_an_invalid_control_blocks_every_decision(runs):
    # The control's relative run was made on another day than any bank:
    # unscored, it would look like a failure and fake a fail-to-pass.
    wrong = {**WINDOW, "start_date": "2024-10-01", "end_date": "2024-10-31"}
    stale = evidence("frozen", nine(0, 5100, [wrong]), "2026-11-19")
    (runs / "frozen--relative.json").write_text(json.dumps(stale))
    result = psv.compare(psv.load_runs(runs), [bank_rows()])
    assert all(d.startswith("no decision") for d in decisions(result).values())
    assert "date: the control is not valid" in result["not_comparable"]
    assert result["variants"]["date"]["vs_frozen"]["comparable"] is False
    assert all(row["fail_to_pass"] == "" for row in result["changelog_rows"])


def test_a_run_with_the_wrong_settings_gets_no_decision(runs):
    # A "results" file that was really a frozen run with fewer tokens.
    mislabelled = evidence("frozen", three("B001", 3, 4800) + three("B002", 1, 5000))
    (runs / "results--batch1.json").write_text(json.dumps(mislabelled))
    result = psv.compare(psv.load_runs(runs), [bank_rows()])
    assert result["settings_problems"]
    assert decisions(result)["results"].startswith("no decision")
    assert decisions(result)["date"].startswith("keep")
    row = next(
        r
        for r in result["changelog_rows"]
        if r["version"] == "01A-229-v2.5-compact-results"
    )
    assert row["decision"].startswith("no decision") and row["pass_to_fail"] == ""

    # The same mistake in the control invalidates everything.
    wrong_control = evidence("date", three("B001", 3, 5000) + three("B002", 1, 5200))
    (runs / "frozen--batch1.json").write_text(json.dumps(wrong_control))
    result = psv.compare(psv.load_runs(runs), [bank_rows()])
    assert all(d.startswith("no decision") for d in decisions(result).values())


def test_runs_that_agree_but_are_not_the_intended_ones_get_no_decision(runs):
    loaded = psv.load_runs(runs)
    # Every variant ran B001 and B002 three times, but B003 was intended too.
    intended = ["B001", "B002", "B003"]
    short = psv.compare(loaded, [bank_rows()], expected_ids=intended, repeats=3)
    with pytest.raises(ValueError, match="repeats"):
        psv.compare(loaded, [bank_rows()], expected_ids=intended)
    assert all(d.startswith("no decision") for d in decisions(short).values())
    assert "frozen: benchmark questions not run: B003" in short["not_comparable"]
    # Two repeats were run where five were intended.
    few = psv.compare(loaded, [bank_rows()], expected_ids=["B001", "B002"], repeats=5)
    assert any("without 5 graded runs" in p for p in few["not_comparable"])
    assert all(d.startswith("no decision") for d in decisions(few).values())
    # No relative-date batch anywhere: the nine questions cannot be skipped.
    for path in runs.glob("*--relative.json"):
        path.unlink()
    none = psv.compare(
        psv.load_runs(runs), [bank_rows()], expected_ids=["B001", "B002"], repeats=3
    )
    assert any(
        p.startswith("frozen: relative-date questions not run: R001, R002")
        for p in none["not_comparable"]
    )
    assert all(d.startswith("no decision") for d in decisions(none).values())
    # And without any resolved bank there is nothing to score against.
    bare = psv.compare(
        psv.load_runs(runs), [], expected_ids=["B001", "B002"], repeats=3
    )
    assert "frozen: no resolved relative-date bank" in bare["not_comparable"]


def test_a_truncated_relative_bank_does_not_pass_as_complete(runs):
    # Banks and runs that both hold only R001: R002 to R009 are still required.
    for path in runs.glob("*--relative.json"):
        data = json.loads(path.read_text())
        data["results"] = [r for r in data["results"] if r["id"] == "R001"]
        path.write_text(json.dumps(data))
    result = psv.compare(
        psv.load_runs(runs),
        [[row for row in bank_rows() if row["bank_id"] == "R001"]],
        expected_ids=["B001", "B002"],
        repeats=3,
    )
    assert any(
        p.startswith("frozen: relative-date questions not run: R002, R003")
        for p in result["not_comparable"]
    )
    assert all(d.startswith("no decision") for d in decisions(result).values())


def test_a_variant_without_its_benchmark_batch_is_reported_not_a_crash(runs):
    (runs / "results--batch1.json").unlink()
    result = psv.compare(
        psv.load_runs(runs), [bank_rows()], expected_ids=["B001", "B002"], repeats=3
    )
    assert decisions(result)["results"].startswith("no decision")
    assert "results: benchmark questions not run: B001, B002" in (
        result["not_comparable"]
    )
    row = next(
        r
        for r in result["changelog_rows"]
        if r["version"] == "01A-229-v2.5-compact-results"
    )
    assert row["commit"] == "abcdef1" and row["decision"].startswith("no decision")
    assert "| `results` |" in psv.comparison_markdown(result)


def test_relative_runs_on_another_date_than_the_control_are_not_paired(runs):
    # The variant ran after midnight on the last day of the month: its "last
    # month" is another month than the control's, so a difference between
    # them says nothing about the variant.
    november = {**WINDOW, "start_date": "2026-11-01", "end_date": "2026-11-30"}
    late = evidence("date", nine(3, 5118, [november]), "2026-12-01")
    (runs / "date--relative.json").write_text(json.dumps(late))
    banks = [bank_rows(), bank_rows("2026-12-01", november)]
    result = psv.compare(psv.load_runs(runs), banks)
    scored = result["variants"]["date"]["relative_date_questions"]["date_resolution"]
    assert scored["runs_with_the_expected_dates"] == 27  # right for its own date
    versus = result["variants"]["date"]["vs_frozen"]
    assert versus["comparable"] is False
    assert "made on 2026-12-01, the control's on 2026-11-20" in (
        versus["suggested_decision"]
    )
    assert decisions(result)["schema"].startswith("revert")  # others unaffected


def test_a_run_recorded_twice_does_not_count_twice(runs):
    # Three copies of repeat 1 are one observation, not three repeats.
    copies = [run_record("B001", 1, True, 4800) for _ in range(3)]
    doubled = evidence("results", copies + three("B002", 1, 5000))
    (runs / "results--batch1.json").write_text(json.dumps(doubled))
    result = psv.compare(
        psv.load_runs(runs), [bank_rows()], expected_ids=["B001", "B002"], repeats=3
    )
    assert "results: runs recorded more than once: B001 repeat 1" in (
        result["not_comparable"]
    )
    assert decisions(result)["results"].startswith("no decision")
    assert decisions(result)["date"].startswith("keep")
    # The same batch loaded twice is caught too, also in the control.
    (runs / "frozen--batch2.json").write_text(
        (runs / "frozen--batch1.json").read_text()
    )
    result = psv.compare(psv.load_runs(runs), [bank_rows()])
    assert all(d.startswith("no decision") for d in decisions(result).values())


def test_relative_runs_spread_over_two_dates_are_not_compared(runs):
    # Control and variant both ran on 20 November and 1 December, but each
    # question on opposite days: the same set of dates, different questions.
    november = {**WINDOW, "start_date": "2026-11-01", "end_date": "2026-11-30"}
    banks = [bank_rows(), bank_rows("2026-12-01", november)]
    for name, first, second in (("frozen", 0, 0), ("date", 3, 3)):
        (runs / f"{name}--relative.json").write_text(
            json.dumps(evidence(name, nine(first, 5100, [WINDOW])[:12]))
        )
        (runs / f"{name}--relative2.json").write_text(
            json.dumps(
                evidence(name, nine(second, 5100, [november])[12:], "2026-12-01")
            )
        )
    loaded = psv.load_runs(runs)
    loaded["frozen"]["relative"] += loaded["frozen"]["bank"][-1:]
    loaded["date"]["relative"] += loaded["date"]["bank"][-1:]
    del loaded["frozen"]["bank"][-1], loaded["date"]["bank"][-1]
    result = psv.compare(loaded, banks)
    assert any("span several run dates" in p for p in result["not_comparable"])
    assert all(d.startswith("no decision") for d in decisions(result).values())


def test_a_setting_that_is_not_the_variants_must_match_the_control(runs):
    # The "results" runs used another sampling setting: a difference from the
    # control could come from that, not from the compact results.
    path = runs / "results--batch1.json"
    hot = json.loads(path.read_text())
    hot["config"]["request_settings"] = {"max_tokens": 2048, "temperature": 1}
    path.write_text(json.dumps(hot))
    result = psv.compare(psv.load_runs(runs), [bank_rows()])
    assert decisions(result)["results"].startswith("no decision")
    assert (
        "results: settings other than the variant's differ from the control: "
        "request_settings" in result["not_comparable"]
    )
    assert decisions(result)["date"].startswith("keep")
    # Another commit or data source is a difference too.
    for key in ("commit", "mcp_data_source", "model"):
        assert key in psv.INVARIANTS


def test_runs_on_another_nasa_power_store_get_no_decision(runs):
    args = dict(today="2026-11-21", expected_ids=["B001", "B002"], repeats=3)
    loaded = psv.load_runs(runs)
    for run in loaded["date"]["bank"] + loaded["date"][psv.RELATIVE]:
        run["config"]["nasa_power_dataset_version"] = "nasa-power-daily-other"
    result = psv.compare(loaded, [bank_rows()], **args)
    decision = result["variants"]["date"]["vs_frozen"]["suggested_decision"]
    assert decision.startswith("no decision")
    assert "nasa_power_dataset_version" in decision
    assert "resolved against NASA POWER nasa-power-daily-test" in decision
    other = result["variants"]["results"]["vs_frozen"]
    assert other["comparable"]

    # A version that is not recorded is not assumed to be the same one.
    loaded = psv.load_runs(runs)
    for name in loaded:
        for run in loaded[name]["bank"] + loaded[name][psv.RELATIVE]:
            del run["config"]["nasa_power_dataset_version"]
    result = psv.compare(loaded, [bank_rows()], **args)
    for name in ("date", "schema", "results", "wording"):
        entry = result["variants"][name]["vs_frozen"]
        assert not entry["comparable"]
    assert any("not recorded in every run" in gap for gap in result["not_comparable"])

    # A bank resolved against another store than the runs used.
    result = psv.compare(psv.load_runs(runs), [bank_rows(version="older")], **args)
    assert not result["variants"]["date"]["vs_frozen"]["comparable"]
    assert any(
        "resolved against NASA POWER older" in g for g in result["not_comparable"]
    )


def test_tokens_missing_from_an_answered_request_give_no_token_result(runs):
    args = dict(today="2026-11-21", expected_ids=["B001", "B002"], repeats=3)
    loaded = psv.load_runs(runs)
    # "results" has fewer tokens and no quality change. Drop one usage.
    del loaded["results"]["bank"][0]["results"][0]["requests"][0]["usage"]
    result = psv.compare(loaded, [bank_rows()], **args)
    entry = result["variants"]["results"]
    assert entry["benchmark"]["requests_without_prompt_tokens"] == 1
    assert entry["benchmark"]["prompt_tokens_median_per_request"] is None
    assert entry["benchmark"]["prompt_tokens_total"] is None
    assert entry["vs_frozen"]["prompt_tokens_median_per_request"] is None
    decision = entry["vs_frozen"]["suggested_decision"]
    assert decision.startswith("no decision") and "token result is unknown" in decision
    row = next(
        r
        for r in result["changelog_rows"]
        if r["version"] == "01A-229-v2.5-compact-results"
    )
    assert row["decision"].endswith("median prompt tokens per request unknown")
    # The same holds for a relative-date run, of the variant or the control.
    for name in ("results", "frozen"):
        loaded = psv.load_runs(runs)
        del loaded[name][psv.RELATIVE][0]["results"][0]["requests"][0]["usage"]
        again = psv.compare(loaded, [bank_rows()], **args)["variants"]["results"]
        assert again["benchmark"]["prompt_tokens_median_per_request"] is not None
        assert again["vs_frozen"]["prompt_tokens_median_per_request"] is None
        assert "token result is unknown" in again["vs_frozen"]["suggested_decision"]
    # A failed request has no usage and does not hide the others' tokens.
    wording = result["variants"]["wording"]["benchmark"]
    assert wording["errors"] == 1 and wording["requests_without_prompt_tokens"] == 0
    assert wording["prompt_tokens_median_per_request"] is not None
    assert psv.suggest([], [], None).startswith("no decision")
    assert psv.suggest(["B001"], [], None).startswith("keep")
    assert psv.suggest([], ["B001"], None).startswith("revert")


def test_compare_needs_a_control(tmp_path):
    with pytest.raises(ValueError, match="no control run"):
        psv.compare(psv.load_runs(tmp_path))


def test_every_versioned_variant_has_a_row_in_this_cards_change_log():
    with psv.CHANGELOG.open(newline="") as handle:
        rows = {row["version"]: row for row in csv.DictReader(handle)}
    versioned = [v for v in psv.VARIANTS.values() if v.version]
    assert [v.name for v in versioned] == psv.LIVE[1:]
    for variant in versioned:
        row = rows[variant.version]
        assert row["change"] == variant.change and row["element"] == variant.element
        # No live comparison yet: no pass counts are claimed.
        assert row["decision"].startswith("pending live comparison one at a time")
        assert row["fail_to_pass"] == row["pass_to_fail"] == ""
        assert (psv.ROOT / row["evidence_file"]).is_file()


# --------------------------------------------------------------------------- #
# Follow-up run (Campaign 2) against Campaign 1: any size, matched on question
# and repeat
# --------------------------------------------------------------------------- #


def campaign1(records):
    """Campaign 1 evidence: every switch off, so no variant key is recorded."""
    return {"config": {"mode": "mcp", "commit": "bc10701"}, "results": records}


def follow_up(
    records, switch="short-schemas-date", commit="abcdef1234567", memory="ledger"
):
    config = {
        "mode": "mcp",
        "commit": commit,
        "prompt_schema_variant": switch,
        "conversation_memory_01A_221": {"mode": memory},
    }
    return {"config": config, "results": records}


FULL = [
    run_record(question, repeat, passed, 5100)
    for question, passes in (("B001", "110"), ("B002", "000"), ("B003", "111"))
    for repeat, passed in enumerate(map(int, passes), 1)
]


def test_follow_up_sample_is_matched_on_question_and_repeat():
    sample = [
        run_record("B001", 1, True, 3900),
        run_record("B001", 2, False, 3900),
        run_record("B001", 3, True, 3900),
        run_record("B002", 1, True, 3900),
        run_record("B002", 2, False, 3900),
        run_record("B002", 3, False, 3900, error=True),
    ]
    result = psv.compare_followup([campaign1(FULL)], [follow_up(sample)])
    assert result["problems"] == [] and result["decision"].startswith("comparable")
    assert result["campaign_1_runs"] == 9 and result["follow_up_runs"] == 6
    assert result["matched_runs"] == 6 and result["matched_questions"] == 2
    assert result["campaign_1_runs_not_in_follow_up"] == 3
    assert result["matched_runs_with_an_error"] == 1 and result["compared_runs"] == 5
    assert result["pass_campaign_1"] == 2 and result["pass_follow_up"] == 3
    assert result["fail_to_pass_by_question"] == {"B001": 1, "B002": 1}
    assert result["pass_to_fail_by_question"] == {"B001": 1}
    assert result["first_request_prompt_tokens_median_campaign_1"] == 5100
    assert result["first_request_prompt_tokens_median_follow_up"] == 3900
    assert result["switches"] == ["short-schemas-date"]
    assert (
        result["answer_pass_campaign_1"] == 2 and result["answer_pass_follow_up"] == 3
    )
    assert result["tool_pass_campaign_1"] == result["tool_pass_follow_up"] == 5
    assert result["endpoint_errors_campaign_1"] == 0
    assert result["endpoint_errors_follow_up"] == 1
    assert (
        result["model_seconds_campaign_1"] == result["model_seconds_follow_up"] == 10.0
    )


def test_follow_up_full_bank_in_batches_gives_the_same_counts_per_run(tmp_path):
    after = [run_record(r["id"], r["repeat"], True, 3900) for r in FULL]
    paths = {}
    for name, parts in (("c2", [FULL[:5], FULL[5:]]), ("fu", [after[:3], after[3:]])):
        paths[name] = []
        for index, part in enumerate(parts):
            path = tmp_path / ("%s-%d.json" % (name, index))
            make = campaign1 if name == "c2" else follow_up
            path.write_text(json.dumps(make(part)))
            paths[name].append(str(path))
    out = tmp_path / "out"
    argv = ["followup", "--campaign1"] + paths["c2"] + ["--followup"] + paths["fu"]
    assert psv.main(argv + ["--out", str(out)]) == 0
    result = json.loads((out / "followup-comparison.json").read_text())
    assert result["matched_runs"] == result["compared_runs"] == 9
    assert result["campaign_1_runs_not_in_follow_up"] == 0
    assert result["fail_to_pass_runs"] == 4 and result["pass_to_fail_runs"] == 0
    assert "matched runs | 9" in (out / "followup-comparison.md").read_text()


@pytest.mark.parametrize(
    "before, after, problem",
    [
        (
            [campaign1(FULL)],
            [follow_up([run_record("B999", 1, True, 1)])],
            "no Campaign 1 run",
        ),
        ([campaign1(FULL)], [follow_up(FULL[:1] + FULL[:1])], "recorded twice"),
        (
            [campaign1(FULL)],
            [follow_up(FULL[:1]), follow_up(FULL[1:2], commit="1234567")],
            "follow up is not one commit",
        ),
        ([campaign1(FULL)], [follow_up(FULL[:1], switch="off")], "records no"),
        (
            [follow_up(FULL)],
            [follow_up(FULL[:1])],
            "Campaign 1 was run with a switch on",
        ),
        (
            [campaign1(FULL)],
            [follow_up(FULL[:1], memory="off")],
            "does not record --conversation-memory ledger",
        ),
        (
            [follow_up(FULL, switch="off")],
            [follow_up(FULL[:1])],
            "conversation_memory_01A_221",
        ),
        (
            [
                {
                    "config": {"mode": "baseline", "commit": "abcdef1234567"},
                    "results": FULL,
                }
            ],
            [follow_up(FULL[:1])],
            "not MCP mode only",
        ),
    ],
)
def test_follow_up_that_cannot_be_compared_gets_no_decision(before, after, problem):
    result = psv.compare_followup(before, after)
    assert result["decision"].startswith("no decision")
    assert any(problem in text for text in result["problems"]), result["problems"]


def test_follow_up_handles_a_resumed_batch_and_its_remapped_repeats(tmp_path):
    """01A-171: the stopped file has repeat 1 and an error row; resume 2 has
    repeats 2 and 3 numbered 1 and 2."""
    stopped = [
        run_record("B001", 1, True, 5100),
        run_record("B002", 1, False, 5100, error=True),
    ]
    resume1 = [run_record("B002", repeat, False, 5100) for repeat in (1, 2, 3)]
    resume2 = [run_record("B001", 1, False, 5100), run_record("B001", 2, True, 5100)]
    after = [run_record(q, r, True, 3900) for q in ("B001", "B002") for r in (1, 2, 3)]
    files = {
        "RUN.json": stopped,
        "RUN-resume1.json": resume1,
        "RUN-resume2.json": resume2,
    }
    paths = []
    for name, records in files.items():
        (tmp_path / name).write_text(json.dumps(campaign1(records)))
        paths.append(str(tmp_path / name))
    (tmp_path / "fu.json").write_text(json.dumps(follow_up(after)))
    out = tmp_path / "out"
    argv = (
        ["followup", "--campaign1"] + paths + ["--followup", str(tmp_path / "fu.json")]
    )
    psv.main(argv + ["--repeat-offset", "RUN-resume2.json=1", "--out", str(out)])
    result = json.loads((out / "followup-comparison.json").read_text())
    assert result["problems"] == []
    assert result["campaign_1_runs"] == result["compared_runs"] == 6
    assert result["pass_campaign_1"] == 2
    assert result["fail_to_pass_by_question"] == {"B001": 1, "B002": 3}
    # Without the offset, repeat 1 of B001 is graded twice: no decision.
    psv.main(argv + ["--out", str(tmp_path / "out2")])
    again = json.loads((tmp_path / "out2" / "followup-comparison.json").read_text())
    assert "B001 repeat 1" in again["decision"]


# --------------------------------------------------------------------------- #
# The follow-up run script, and the short texts against the default wording
# --------------------------------------------------------------------------- #

FOLLOWUP = psv.ROOT / "scripts/evaluation/run_prompt_schema_followup.sh"


def test_follow_up_script_refuses_without_campaign_1_and_approval():
    printed = subprocess.run(
        ["bash", str(FOLLOWUP), "--print-switches"], capture_output=True, text=True
    )
    assert set(printed.stdout.split()) == set(runner.PROMPT_SCHEMA_VARIANTS)
    approved = {"LIVE_COMPARISON_APPROVED_BY_MATT": "yes"}
    cases = (
        ({}, "has not approved"),
        ({"CAMPAIGN_2_COMPLETE": "yes"}, "has not approved"),
        ({**approved, "TEAM_AURORA_PLACE_CODES": "on"}, "TEAM_AURORA_PLACE_CODES"),
        ({**approved, "TEAM_AURORA_PLACE_CODES": ""}, "TEAM_AURORA_PLACE_CODES"),
        (approved, "FROZEN_COMMIT not set"),
    )
    for env, reason in cases:
        refused = subprocess.run(
            ["bash", str(FOLLOWUP)],
            capture_output=True,
            text=True,
            env={
                "PATH": "/usr/bin:/bin",
                "HOME": "/nonexistent",
                "SIZE": "sample",
                **env,
            },
        )
        assert refused.returncode == 2 and "PREFLIGHT FAILED" in refused.stderr
        assert reason in refused.stderr, (env, refused.stderr)
    text = FOLLOWUP.read_text()
    # Campaign 2 is this run now: no "Campaign 2 complete" gate (13 November).
    assert "CAMPAIGN_2_COMPLETE" not in text
    assert "SWITCH=${SWITCH:-short-schemas-date}" in text
    assert text.index("TEAM_AURORA_PLACE_CODES+set") < text.index(
        "/etc/team-aurora/.env"
    )
    assert text.index("worktree not clean") < text.index("/etc/team-aurora/.env")
    assert "-commit.txt" in text
    # Campaign 1's request settings (01A-224 commands).
    assert "PAUSE_ARGS=${PAUSE_ARGS:---no-pause}" in text and "TIMEOUT:-90" in text
    # The key is loaded only after every check has passed.
    assert text.index("LIVE_COMPARISON_APPROVED_BY_MATT:-") < text.index(
        "/etc/team-aurora/.env"
    )
    assert text.index("HEAD is not FROZEN_COMMIT") < text.index("/etc/team-aurora/.env")
    assert "--mode mcp" in text and "--mode baseline" not in text
    assert '--prompt-schema-variant "$SWITCH"' in text and "--steps-out" in text
    assert "REPEATS=3" in text and "STARTS=(0 69 139 208); COUNTS=(69 70 69 69)" in text
    sample = (psv.ROOT / "docs/evaluation/01A-222/sample.csv").read_text().splitlines()
    assert sample[0].startswith("bank_id,") and len(sample) == 103


def test_follow_up_defaults_to_the_committed_campaign_1_files(tmp_path):
    """No --campaign1: the six 01A-171 MCP files, resume 2 shifted by one.

    A follow-up made of Campaign 1's own graded runs pairs all 277 questions
    x 3 repeats and reproduces Campaign 1's published counts (01A-171 README:
    answer 726, tool 806, pass 720)."""
    assert psv.CAMPAIGN_1_DIR == psv.ROOT / "docs/evaluation/01A-171"
    assert all((psv.CAMPAIGN_1_DIR / name).is_file() for name in psv.CAMPAIGN_1_MCP)
    runs = {}
    for name in psv.CAMPAIGN_1_MCP:
        evidence = json.loads((psv.CAMPAIGN_1_DIR / name).read_text())
        assert evidence["config"]["commit"].startswith("bc10701")
        shift = psv.CAMPAIGN_1_REPEAT_OFFSETS.get(name, 0)
        for record in evidence["results"]:
            if record["verdict"] != "error":
                runs[(record["id"], record["repeat"] + shift)] = {
                    **record,
                    "repeat": record["repeat"] + shift,
                }
    path = tmp_path / "fu.json"
    path.write_text(json.dumps(follow_up(list(runs.values()), commit="f" * 40)))
    out = tmp_path / "out"
    assert psv.main(["followup", "--followup", str(path), "--out", str(out)]) == 0
    result = json.loads((out / "followup-comparison.json").read_text())
    assert result["problems"] == [], result["problems"]
    assert result["campaign_1_runs"] == result["matched_runs"] == 831
    assert result["compared_runs"] == 831 and result["matched_questions"] == 277
    assert result["answer_pass_campaign_1"] == 726
    assert result["tool_pass_campaign_1"] == 806
    assert result["pass_campaign_1"] == result["pass_follow_up"] == 720
    assert result["commits"]["campaign_1"] == [
        "bc10701d0eb7cc7ff4a7ca93a542e3fb91cc4e39"
    ]
    # The 14 multi-turn questions of 01A-221 (#138 with the memory); the rest
    # are single-turn (#138 alone). The two parts add up to the whole.
    single, multi = result["by_turns"]["single_turn"], result["by_turns"]["multi_turn"]
    assert multi["questions"] == 14 and multi["compared_runs"] == 42
    assert single["questions"] == 263 and single["compared_runs"] == 789
    for name in ("pass_campaign_1", "answer_pass_campaign_1", "tool_pass_campaign_1"):
        assert single[name] + multi[name] == result[name]
    assert "multi-turn" in (out / "followup-comparison.md").read_text()


def test_follow_up_splits_single_turn_from_multi_turn_questions():
    """Multi-turn = the record has earlier turns (history) on either side."""
    before = [dict(r) for r in FULL]
    for record in before:
        if record["id"] == "B002":
            record["history"] = ["an earlier question"]
    after = [run_record(r["id"], r["repeat"], True, 3900) for r in FULL]
    result = psv.compare_followup([campaign1(before)], [follow_up(after)])
    assert result["problems"] == []
    assert result["conversation_memory"] == ["ledger"]
    multi = result["by_turns"]["multi_turn"]
    single = result["by_turns"]["single_turn"]
    assert multi["questions"] == 1 and multi["compared_runs"] == 3
    assert multi["pass_campaign_1"] == 0 and multi["pass_follow_up"] == 3
    assert multi["fail_to_pass_runs"] == 3
    assert single["questions"] == 2 and single["compared_runs"] == 6
    assert single["pass_campaign_1"] == 5 and single["fail_to_pass_runs"] == 1


def test_follow_up_script_turns_the_memory_on_and_the_runner_records_it():
    from scripts.integration import conversation_memory as cm

    text = FOLLOWUP.read_text()
    assert (
        "MEMORY_ARGS=(--conversation-memory ledger --memory-dialogue-turns %d "
        "--memory-max-facts %d)" % (cm.DEFAULT_DIALOGUE_TURNS, cm.DEFAULT_MAX_FACTS)
    ) in text
    # Campaign 2 is the one runner flag; the all-on run keeps the switches.
    assert "RUN_ARGS=(--campaign 2)" in text and '"${RUN_ARGS[@]}"' in text
    assert '--prompt-schema-variant "$SWITCH" "${MEMORY_ARGS[@]}"' in text
    # The runner parses the flags and records the memory in the evidence.
    args = runner.argparse.Namespace(
        conversation_memory=cm.MODE_LEDGER,
        memory_dialogue_turns=cm.DEFAULT_DIALOGUE_TURNS,
        memory_max_facts=cm.DEFAULT_MAX_FACTS,
    )
    recorded = runner.memory_config(runner.MODE_MCP, args)
    assert recorded["mode"] == cm.MODE_LEDGER == psv.FOLLOWUP_MEMORY_MODE
    assert (
        recorded
        == cm.MemoryConfig(
            dialogue_turns=cm.DEFAULT_DIALOGUE_TURNS, max_facts=cm.DEFAULT_MAX_FACTS
        ).as_config()
    )
    assert (
        '"conversation_memory_01A_221": memory_config(mode, args)'
        in (runner.ROOT / "scripts/integration/climategpt_mcp_nl.py").read_text()
    )


def test_short_drift_names_the_short_texts_to_review(monkeypatch, capsys):
    from src.mcp import tool_descriptions as describe

    report = psv.short_drift()
    assert set(report) == set(describe.FROZEN) | {"parameters"}
    assert set(report.values()) <= {"current", "review"}
    name = next(iter(describe.FROZEN))
    monkeypatch.setitem(describe.FROZEN, name, describe.FROZEN[name] + " Edited.")
    monkeypatch.setitem(describe.FROZEN, "a_new_tool", "New.")
    report = psv.short_drift()
    assert report[name] == "review" and report["a_new_tool"] == "no short text"
    assert psv.main(["short-drift"]) == 1
    assert name in capsys.readouterr().out
