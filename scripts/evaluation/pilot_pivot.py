"""Build the 01A-153 pilot evidence workbook (raw rows + pivot summaries) from the regraded runs."""

import csv
import json
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.table import Table, TableStyleInfo

DIR = Path(__file__).resolve().parents[2] / "docs/evaluation/01A-153"
RUNS = [
    (
        "baseline",
        "pilot-baseline-2026-10-15.json",
        "regrade-pilot-baseline-2026-10-15.json",
    ),
    (
        "mcp_full",
        "pilot-mcp-2026-10-15-full.json",
        "regrade-pilot-mcp-2026-10-15-full.json",
    ),
    (
        "mcp_symlink",
        "pilot-mcp-2026-10-16-symlink.json",
        "regrade-pilot-mcp-2026-10-16-symlink.json",
    ),
]
COLS = [
    "run",
    "id",
    "category",
    "repeat",
    "question",
    "verdict",
    "answer_verdict",
    "tool_verdict",
    "pass",
    "reasons",
    "review_flags",
    "tools_called",
    "n_tool_calls",
    "mcp_errors",
    "latency_s",
    "http_statuses",
    "final_response",
]


def rows():
    for run, raw_name, regrade_name in RUNS:
        raw = {
            (r["id"], r["repeat"]): r
            for r in json.loads((DIR / raw_name).read_text())["results"]
        }
        for g in json.loads((DIR / regrade_name).read_text())["results"]:
            r = raw[(g["id"], g["repeat"])]
            calls = r.get("tool_calls") or []
            yield {
                "run": run,
                "id": g["id"],
                "category": r.get("category"),
                "repeat": g["repeat"],
                "question": r.get("question"),
                "verdict": g["verdict"],
                "answer_verdict": g["answer"]["verdict"],
                "tool_verdict": g["tool"]["verdict"],
                "pass": 1 if g["verdict"] == "pass" else 0,
                "reasons": "; ".join(g["answer"]["reasons"] + g["tool"]["reasons"]),
                "review_flags": "; ".join(g.get("review_flags") or []),
                "tools_called": "; ".join(c["name"] for c in calls),
                "n_tool_calls": len(calls),
                "mcp_errors": r.get("mcp_errors_seen", 0),
                "latency_s": r.get("latency_seconds"),
                "http_statuses": " ".join(map(str, r.get("http_statuses") or [])),
                "final_response": r.get("final_response"),
            }


def pivot(wb, title, data, key, label):
    ws = wb.create_sheet(title)
    runs = [r for r, *_ in RUNS]
    keys = sorted({d[key] for d in data})
    head = (
        [label]
        + [f"{r} pass" for r in runs]
        + [f"{r} runs" for r in runs]
        + [f"{r} rate" for r in runs]
    )
    ws.append(head)
    n = len(data) + 1
    for i, k in enumerate(keys, start=2):
        ws.cell(i, 1, k)
        for j, r in enumerate(runs):
            crit = f'Raw!$A$2:$A${n},"{r}",Raw!${"B" if key == "id" else "C"}$2:${"B" if key == "id" else "C"}${n},$A{i}'
            p, c = get_column_letter(2 + j), get_column_letter(2 + len(runs) + j)
            ws[f"{p}{i}"] = f"=SUMIFS(Raw!$I$2:$I${n},{crit})"
            ws[f"{c}{i}"] = f"=COUNTIFS({crit})"
            ws[f"{get_column_letter(2 + 2 * len(runs) + j)}{i}"] = (
                f'=IF({c}{i}=0,"",{p}{i}/{c}{i})'
            )
            ws[f"{get_column_letter(2 + 2 * len(runs) + j)}{i}"].number_format = "0%"
    t = len(keys) + 2
    ws.cell(t, 1, "TOTAL").font = Font(bold=True)
    for col in range(2, 2 + 2 * len(runs)):
        L = get_column_letter(col)
        ws[f"{L}{t}"] = f"=SUM({L}2:{L}{t - 1})"
    for j in range(len(runs)):
        p, c, rc = (
            get_column_letter(2 + j),
            get_column_letter(2 + len(runs) + j),
            get_column_letter(2 + 2 * len(runs) + j),
        )
        ws[f"{rc}{t}"] = f"={p}{t}/{c}{t}"
        ws[f"{rc}{t}"].number_format = "0%"
    for c in ws[1] + ws[t]:
        c.font = Font(bold=True)
    for c in ws[1]:
        c.fill = PatternFill("solid", fgColor="DDEBF7")
    ws.column_dimensions["A"].width = 32
    ws.freeze_panes = "B2"
    if key == "id":
        ws.cell(1, len(head) + 1, "category").font = Font(bold=True)
        cat = {d["id"]: d["category"] for d in data}
        for i, k in enumerate(keys, start=2):
            ws.cell(i, len(head) + 1, cat[k])


def main():
    data = list(rows())
    with (DIR / "pilot-evidence.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, COLS)
        w.writeheader()
        w.writerows(data)
    wb = Workbook()
    ws = wb.active
    ws.title = "Raw"
    ws.append(COLS)
    for d in data:
        ws.append([d[c] for c in COLS])
    ref = f"A1:{get_column_letter(len(COLS))}{len(data) + 1}"
    tab = Table(displayName="PilotRuns", ref=ref)
    tab.tableStyleInfo = TableStyleInfo(name="TableStyleMedium2", showRowStripes=True)
    ws.add_table(tab)
    ws.freeze_panes = "C2"
    pivot(wb, "By category", data, "category", "category")
    pivot(wb, "By question", data, "id", "question id")
    wb.move_sheet("Raw", offset=2)
    wb.active = 0
    wb.save(DIR / "pilot-evidence.xlsx")
    for run, *_ in RUNS:
        sub = [d for d in data if d["run"] == run]
        print(run, sum(d["pass"] for d in sub), "/", len(sub))


if __name__ == "__main__":
    main()
