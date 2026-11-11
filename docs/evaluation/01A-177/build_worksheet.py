"""Build the 01A-177 failure-diagnosis worksheet from a graded file and a steps file.

    python build_worksheet.py GRADED.json STEPS.json DECISIONS.csv OUT.xlsx

GRADED.json   the 01A-172 graded file (e.g. docs/evaluation/01A-172/before-sample/graded.json)
STEPS.json    the matching MCP steps file (e.g. docs/evaluation/01A-223/01A-223-mcp-20261103-steps.json)
DECISIONS.csv decisions already taken (failure-diagnoses.csv). Runs listed there are pre-filled;
              new failing runs (for example from Campaign 1) are left blank for a person to decide.
OUT.xlsx      the worksheet to write

Only MCP runs that failed are listed. The sheet follows the 01A-155 method: one first incorrect
step and one primary cause per failing run. A 'screen' column lists numbers that appear in the
answer but in no tool result; it is a screen only (a number the model calculated also appears).
"""
import csv
import json
import re
import sys

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

STEPS = ["question", "tool_selection", "tool_arguments", "tool_execution", "final_answer", "grader_verdict"]
CAUSES = ["model", "grader", "mcp_design", "data", "question", "capability_gap"]
NUM = re.compile(r"(?<![\w.])-?\d[\d,]*\.?\d*")
SKIP = {0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 12, 24, 30, 100, 365, 1000}


def nums(text):
    out = []
    for m in NUM.findall(text or ""):
        try:
            out.append(float(m.replace(",", "").rstrip(".")))
        except ValueError:
            pass
    return out


def walk(o, acc):
    if isinstance(o, dict):
        for v in o.values():
            walk(v, acc)
    elif isinstance(o, list):
        for v in o:
            walk(v, acc)
    elif isinstance(o, bool):
        pass
    elif isinstance(o, (int, float)):
        acc.append(float(o))
    elif isinstance(o, str):
        acc.extend(nums(o))


def untraced(rec, final):
    pool = []
    for t in rec["step_7_tool_response"] or []:
        walk(t.get("result"), pool)
    pool += nums(rec["step_1_user_query"]["text"])
    fn = [x for x in nums(final) if not (1900 <= x <= 2100) and x not in SKIP]
    return [x for x in fn if not any(abs(x - b) <= max(0.006 * abs(b), 0.006) for b in pool)]


def reasons(r):
    a = r["checklist"] if (r.get("answer_graded_by") or "").startswith("key") else r["runner_answer"]
    return "; ".join((a or {}).get("reasons", []))


def main(graded_path, steps_path, decisions_path, out):
    g = json.load(open(graded_path, encoding="utf-8"))
    steps = {r["question_id"]: r for r in json.load(open(steps_path, encoding="utf-8"))["records"]}
    decided = {r["question_id"]: r for r in csv.DictReader(open(decisions_path, encoding="utf-8"))}
    fails = sorted((r for r in g["runs"] if r["mode"] == "mcp" and r["verdict"] == "fail"), key=lambda r: r["id"])

    head = ["Run", "Cat.", "Difficulty", "Persona", "Question", "Expected tools", "Tools called",
            "Tool result status", "Answer verdict", "Tool verdict", "Grader reasons (automatic)", "Review flags",
            "Final answer (start)", "Numbers not in any tool result (screen)",
            "FIRST WRONG STEP", "PRIMARY CAUSE", "EXPLANATION (evidence)", "RECOMMENDED ACTION", "HAND-OFF",
            "Reviewer and date"]
    wb = Workbook()
    ws = wb.active
    ws.title = "Failures"
    ws.append(head)
    for r in fails:
        rec = steps[r["id"]]
        final = r.get("final_response") or ""
        d = decided.get(r["id"], {})
        ws.append([
            r["id"], r["category"], r["difficulty"], r["persona"], r["question"],
            ", ".join((rec["expected"] or {}).get("tools") or []) or "none",
            ", ".join(r.get("tool_calls") or []) or "none",
            ", ".join(sorted({str(t.get("status")) for t in rec["step_7_tool_response"] or []})) or "none",
            r["answer_verdict"], r["tool_verdict"], reasons(r), "; ".join(r.get("flags") or []),
            final[:600], ", ".join(f"{x:g}" for x in untraced(rec, final)[:6]),
            d.get("first_wrong_step", ""), d.get("cause", ""), d.get("explanation", ""),
            d.get("recommended_action", ""), d.get("handoff", ""), "",
        ])
    widths = [8, 6, 12, 8, 40, 28, 28, 14, 9, 9, 28, 26, 60, 18, 18, 14, 60, 40, 18, 18]
    fill = PatternFill("solid", fgColor="1F5C2E")
    yellow = PatternFill("solid", fgColor="FFF2CC")
    side = Side(style="thin", color="BBBBBB")
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    for c in ws[1]:
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = fill
        c.alignment = Alignment(wrap_text=True, vertical="center")
    for row in ws.iter_rows(min_row=2):
        for c in row:
            c.alignment = Alignment(wrap_text=True, vertical="top")
            c.border = Border(top=side, bottom=side, left=side, right=side)
        for c in row[14:20]:
            c.fill = yellow
    ws.freeze_panes = "B2"
    n = max(ws.max_row, 2)
    for col, vals in ((15, STEPS), (16, CAUSES)):
        dv = DataValidation(type="list", formula1='"' + ",".join(vals) + '"', allow_blank=True)
        ws.add_data_validation(dv)
        dv.add(f"{get_column_letter(col)}2:{get_column_letter(col)}{n}")

    su = wb.create_sheet("Summary", 0)
    su.append(["Summary (counts the confirmed columns on the Failures sheet)"])
    su["A1"].font = Font(bold=True, size=13)
    su.append(["Failures", f"=COUNTA(Failures!A2:A{n})"])
    su.append(["With a first wrong step", f"=COUNTA(Failures!O2:O{n})"])
    su.append([])
    persons = sorted({r["persona"] for r in g["runs"] if r["mode"] == "mcp"})
    cats = sorted({r["category"] for r in g["runs"] if r["mode"] == "mcp"})
    for title, col, vals in (("Primary cause", "P", CAUSES), ("First wrong step", "O", STEPS), ("Category", "B", cats),
                             ("Difficulty", "C", ["easy", "intermediate", "challenging"]), ("Persona", "D", persons)):
        su.append([title, "Failures"])
        su.cell(su.max_row, 1).font = Font(bold=True)
        su.cell(su.max_row, 2).font = Font(bold=True)
        for v in vals:
            su.append([v, f"=COUNTIF(Failures!{col}2:{col}{n},A{su.max_row + 1})"])
        su.append([])
    su.column_dimensions["A"].width = 40
    wb.save(out)
    print(f"{len(fails)} failures, {sum(1 for r in fails if r['id'] in decided)} pre-filled -> {out}")


if __name__ == "__main__":
    if len(sys.argv) != 5:
        sys.exit(__doc__)
    main(*sys.argv[1:])
