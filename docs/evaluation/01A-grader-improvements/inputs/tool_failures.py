#!/usr/bin/env python3
"""Compare the tool-verdict failures of Campaign 1 and Campaign 2 (MCP mode), run by run.

Reads docs/evaluation/01A-172/campaign1/graded.json, the Campaign 2 graded file and the Campaign 2
step files under docs/evaluation/01A-174/evidence/campaign2/ (all read only). Writes
tool_failures.csv and tool_failures_summary.json in the parent folder.
Both campaigns are matched on (question, repeat). The tool verdict is an automatic verdict in both
campaigns. Run from the repository root: python3 -I docs/evaluation/01A-grader-improvements/inputs/tool_failures.py
Standard library only.
"""
import collections, csv, glob, json, os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.dirname(HERE)
ROOT = os.path.abspath(os.path.join(OUT, "..", "..", ".."))
C1 = os.path.join(ROOT, "docs", "evaluation", "01A-172", "campaign1", "graded.json")
C2DIR = os.path.join(ROOT, "docs", "evaluation", "01A-174", "evidence", "campaign2")
VALID = {
    "get_global_solar_atlas_annual_pv_power_potential_at_location",
    "get_global_solar_atlas_annual_pv_power_potential_area_mean",
    "compare_global_solar_atlas_pv_power_potential_between_locations",
    "get_nasa_power_daily_solar_and_weather_at_location",
    "get_nasa_power_seasonal_cycle_at_location",
    "compare_nasa_power_periods_at_location",
    "list_available_solar_and_weather_data_sources_and_locations",
}


def mcp(runs):
    out = {}
    for r in runs:
        if r["mode"] == "mcp":
            tv = r.get("final", {}).get("tool") or r.get("tool_verdict")
            out[(r["id"], r["repeat"])] = (tv, ";".join(r.get("tool_reasons") or []), r["category"])
    return out


def unknown_tools(pattern):
    found = collections.defaultdict(list)
    for f in sorted(glob.glob(pattern)):
        for r in json.load(open(f))["records"]:
            for rd in r["step_5_tool_selection"]["rounds"]:
                for t in rd.get("attempted_tools") or []:
                    n = t if isinstance(t, str) else (t.get("tool") or t.get("name"))
                    if n not in VALID:
                        found[(r["question_id"], int(r["repeat"]))].append(n)
    return found


def main():
    a = mcp(json.load(open(C1))["runs"])
    g2 = sorted(glob.glob(os.path.join(C2DIR, "*campaign2-graded*.json")))[0]
    b = mcp(json.load(open(g2))["runs"])
    unk2 = unknown_tools(os.path.join(C2DIR, "*-steps.json"))
    unk1 = unknown_tools(os.path.join(ROOT, "docs", "evaluation", "01A-171", "RUN-mcp-*-steps.json"))
    keys = sorted(set(a) | set(b))
    rows = []
    for k in keys:
        if (a.get(k, ("",))[0] == "fail") or (b.get(k, ("",))[0] == "fail"):
            rows.append({"question_id": k[0], "repeat": k[1], "category": (b.get(k) or a.get(k))[2],
                         "campaign1_tool": a.get(k, ("",))[0], "campaign1_reasons": a.get(k, ("", ""))[1],
                         "campaign2_tool": b.get(k, ("",))[0], "campaign2_reasons": b.get(k, ("", ""))[1],
                         "campaign2_unknown_tool_names": ";".join(unk2.get(k, []))})
    with open(os.path.join(OUT, "tool_failures.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader(); w.writerows(rows)
    fa = {k for k, v in a.items() if v[0] == "fail"}
    fb = {k for k, v in b.items() if v[0] == "fail"}
    reasons = lambda m, s: dict(collections.Counter(m[k][1] for k in s).most_common())
    summ = {"runs_per_campaign": len(a), "campaign1_tool_fail": len(fa), "campaign2_tool_fail": len(fb),
            "fail_in_both": len(fa & fb), "newly_failing_in_campaign2": len(fb - fa), "fixed_in_campaign2": len(fa - fb),
            "campaign1_reasons": reasons(a, fa), "campaign2_reasons": reasons(b, fb),
            "unknown_tool_runs_campaign1": len(unk1), "unknown_tool_runs_campaign2": len(unk2),
            "unknown_tool_names_campaign2": dict(collections.Counter(n for v in unk2.values() for n in v).most_common())}
    with open(os.path.join(OUT, "tool_failures_summary.json"), "w", encoding="utf-8") as fh:
        json.dump(summ, fh, indent=2); fh.write("\n")
    print(json.dumps(summ, indent=2))


main()
