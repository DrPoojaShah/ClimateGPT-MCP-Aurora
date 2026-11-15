"""Figures for the Campaign 1 results (card 182).

Usage:  python3 make_figures_182.py REPO_ROOT OUT_DIR
REPO_ROOT is a checkout of main that contains docs/evaluation/01A-171 (Campaign 1 evidence), docs/evaluation/01A-172/campaign1/graded.json and docs/evaluation/01A-215/campaign-1.

Figures 1 and 2 use the final verdict of every run in docs/evaluation/01A-172/campaign1/graded.json (run["final"]["verdict"]).
Figures 3 and 4 (tokens and time per run) are final: they use the token profiles of the before sample and of Campaign 1, and the evidence batches of Campaign 2 (docs/evaluation/01A-174/evidence/campaign2/, MCP mode only, same 102 questions).
"""
import collections, csv, glob, json, os, statistics, sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker

ROOT, OUT = sys.argv[1], sys.argv[2]
os.makedirs(OUT, exist_ok=True)
BASE, MCP = "#6B7A8F", "#1B7F79"      # baseline, MCP
BEFORE, AFTER = "#B9C4D0", "#1B7F79"
plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False, "figure.dpi": 200})

# ------------------------------------------------------------------ data
def read_requests(path, mode):
    return [r for r in csv.DictReader(open(path, encoding="utf8")) if r["mode"] == mode]

def pct(vals, p):  # same linear method as scripts/evaluation/token_profile.py (pct)
    v = sorted(vals); k = (len(v) - 1) * p / 100; f = int(k); c = min(f + 1, len(v) - 1)
    return v[f] + (v[c] - v[f]) * (k - f)

P215 = os.path.join(ROOT, "docs/evaluation/01A-215")
before_mcp = read_requests(P215 + "/before-sample/requests.csv", "mcp")
after_mcp = read_requests(P215 + "/campaign-1/mcp-paired-102/requests.csv", "mcp")
before_base = read_requests(P215 + "/before-sample/requests.csv", "baseline")
after_base = read_requests(P215 + "/campaign-1/baseline-paired-102/requests.csv", "baseline")

def read_campaign2(root, ids):
    """Requests of the Campaign 2 evidence batches for the given question ids (MCP mode only)."""
    rows = []
    pattern = os.path.join(root, "docs/evaluation/01A-174/evidence/campaign2/01A-229-followup-short-schemas-date-full-*-batch[0-9].json")
    for f in sorted(glob.glob(pattern)):
        for r in json.load(open(f, encoding="utf8"))["results"]:
            if r["id"] not in ids: continue
            for q in r.get("requests") or []:
                rows.append({"file": os.path.basename(f), "question_id": r["id"], "repeat": str(r["repeat"]),
                             "prompt_tokens": str((q.get("usage") or {})["prompt_tokens"]), "latency_s": str(q.get("latency_seconds") or 0)})
    return rows

paired_ids = {r["bank_id"] for r in csv.DictReader(open(os.path.join(ROOT, "docs/evaluation/01A-222/sample.csv"), encoding="utf8"))}
after2_mcp = read_campaign2(ROOT, paired_ids)

def run_times(rows):
    t = collections.defaultdict(float)
    for r in rows: t[(r["file"], r["question_id"], r["repeat"])] += float(r["latency_s"] or 0)
    return list(t.values())

# ------------------------------------------------------------------ figure 3: tokens per request
pb = [int(r["prompt_tokens"]) for r in before_mcp]; pa = [int(r["prompt_tokens"]) for r in after_mcp]; pc = [int(r["prompt_tokens"]) for r in after2_mcp]
C2COL = "#E1B12C"
fig, (a1, a2) = plt.subplots(1, 2, figsize=(9.6, 5.4), gridspec_kw={"width_ratios": [1.5, 1]})
labels = ["Median", "90th\npercentile", "95th\npercentile"]
vb = [statistics.median(pb), pct(pb, 90), pct(pb, 95)]; va = [statistics.median(pa), pct(pa, 90), pct(pa, 95)]; vc = [statistics.median(pc), pct(pc, 90), pct(pc, 95)]
x = range(3); w = 0.27
b1 = a1.bar([i - w for i in x], vb, w, color=BEFORE, label="Before sample (102 questions, 237 requests)")
b2 = a1.bar([i for i in x], va, w, color=AFTER, label="Campaign 1 (same 102 questions, %d requests)" % len(pa))
b3 = a1.bar([i + w for i in x], vc, w, color=C2COL, label="Campaign 2 (same 102 questions, %d requests)" % len(pc))
for bars in (b1, b2, b3):
    for b in bars: a1.text(b.get_x() + b.get_width() / 2, b.get_height() + 500, f"{b.get_height():,.0f}", ha="center", fontsize=6.5, bbox={"facecolor": "white", "edgecolor": "none", "pad": 0.8})
a1.axhline(5000, color="#C0392B", ls="--", lw=1, label="5,000 tokens: the partner's target (guidance)")
a1.axhline(8000, color="#E67E22", ls="--", lw=1, label="8,000 tokens: the partner's maximum (guidance)")
a1.set_xticks(list(x)); a1.set_xticklabels(labels); a1.set_ylabel("Prompt tokens per request"); a1.set_ylim(0, 23500); a1.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:,.0f}"))
a1.set_title("MCP mode, same 102 questions", fontsize=9, loc="left")
a1.legend(frameon=False, fontsize=7.5, loc="upper center", bbox_to_anchor=(0.5, -0.12), ncol=1)
sh = lambda v, t: 100 * sum(1 for p in v if p > t) / len(v)
cats = ["Over 5,000\ntokens", "Over 8,000\ntokens"]
sb = [sh(pb, 5000), sh(pb, 8000)]; sa = [sh(pa, 5000), sh(pa, 8000)]; sc = [sh(pc, 5000), sh(pc, 8000)]
c1 = a2.bar([i - w for i in range(2)], sb, w, color=BEFORE); c2 = a2.bar([i for i in range(2)], sa, w, color=AFTER); c3 = a2.bar([i + w for i in range(2)], sc, w, color=C2COL)
for bars in (c1, c2, c3):
    for b in bars: a2.text(b.get_x() + b.get_width() / 2, b.get_height() + 1.5, f"{b.get_height():.1f}%", ha="center", fontsize=7)
a2.set_xticks(range(2)); a2.set_xticklabels(cats); a2.set_ylabel("Share of requests (%)"); a2.set_ylim(0, 115)
fig.tight_layout(); fig.savefig(os.path.join(OUT, "figure3_tokens_per_request_before_after.png"), bbox_inches="tight"); plt.close(fig)

# ------------------------------------------------------------------ figure 4: time per run
data = [run_times(before_base), run_times(after_base), run_times(before_mcp), run_times(after_mcp), run_times(after2_mcp)]
POS = [1, 2, 3.6, 4.6, 5.6]
fig, ax = plt.subplots(figsize=(7.4, 3.9))
bp = ax.boxplot(data, whis=(5, 95), showfliers=False, patch_artist=True, widths=0.55,
                medianprops={"color": "black"}, positions=POS)
for patch, col in zip(bp["boxes"], [BEFORE, BASE, BEFORE, AFTER, C2COL]): patch.set_facecolor(col)
for d, pos in zip(data, POS):
    ax.text(pos, statistics.median(d) + 0.7, f"{statistics.median(d):.1f} s", ha="center", fontsize=8, fontweight="bold")
ax.set_xticks([1.5, 4.6]); ax.set_xticklabels(["Baseline (no tools)\nbefore | Campaign 1", "MCP (with tools)\nbefore | Campaign 1 | Campaign 2"])
ax.set_ylabel("Time per run (seconds)"); ax.set_ylim(0, 30)
ax.set_title("Boxes: 25th to 75th percentile; whiskers: 5th to 95th percentile; line: median. Campaign 2 ran in MCP mode only", fontsize=8, loc="left")
fig.tight_layout(); fig.savefig(os.path.join(OUT, "figure4_time_per_run_before_after.png")); plt.close(fig)

# ------------------------------------------------------------------ figures 1 and 2: accuracy (final verdicts)
# Reads the final verdict of every run (run["final"]["verdict"]) from the graded file of 01A-172:
# the verdict of a review sheet where a person (or a checked model draft) decided, the verdict both
# AI graders agree on where no sheet holds the run, otherwise the automatic verdict.
bank = {r["bank_id"]: r for r in csv.DictReader(open(os.path.join(ROOT, "docs/testing/01A-151-question-generation/question_bank.csv"), encoding="utf8"))}
runs = {"baseline": {}, "mcp": {}}
for r in json.load(open(os.path.join(ROOT, "docs/evaluation/01A-172/campaign1/graded.json"), encoding="utf8"))["runs"]:
    runs[r["mode"]][(r["id"], r["repeat"])] = r["final"]["verdict"] == "pass"

fig, ax = plt.subplots(figsize=(7.2, 3.9))
cats = sorted({b["category_id"] for b in bank.values()})
def rate(mode, c):
    v = [p for (i, rp), p in runs[mode].items() if bank[i]["category_id"] == c]; return 100 * sum(v) / len(v)
x = range(len(cats))
ax.bar([i - w / 2 for i in x], [rate("baseline", c) for c in cats], w, color=BASE, label="Baseline (no tools)")
ax.bar([i + w / 2 for i in x], [rate("mcp", c) for c in cats], w, color=MCP, label="MCP (with tools)")
for i, c in zip(x, cats):
    ax.text(i - w / 2, rate("baseline", c) + 1.5, "%.1f" % rate("baseline", c), ha="center", fontsize=6.5)
    ax.text(i + w / 2, rate("mcp", c) + 1.5, "%.1f" % rate("mcp", c), ha="center", fontsize=6.5)
ax.set_xticks(list(x)); ax.set_xticklabels(cats); ax.set_xlabel("Question category"); ax.set_ylabel("Runs passed (%)"); ax.set_ylim(0, 105)
ax.legend(frameon=False, fontsize=8, ncol=2, loc="upper center", bbox_to_anchor=(0.5, 1.12))
fig.tight_layout(); fig.savefig(os.path.join(OUT, "figure1_pass_rate_by_category.png")); plt.close(fig)

fig, (a1, a2) = plt.subplots(1, 2, figsize=(8.2, 3.9), gridspec_kw={"width_ratios": [1, 1.1]})
for k, (mode, col, lab) in enumerate((("baseline", BASE, "Baseline"), ("mcp", MCP, "MCP"))):
    vals = [100 * sum(p for (i, rp), p in runs[mode].items() if rp == r) / sum(1 for (i, rp) in runs[mode] if rp == r) for r in (1, 2, 3)]
    a1.bar([r + (k - 0.5) * w for r in (1, 2, 3)], vals, w, color=col, label=lab)
    for r, v in zip((1, 2, 3), vals): a1.text(r + (k - 0.5) * w, v + 1.5, f"{v:.0f}%", ha="center", fontsize=8)
a1.set_xticks([1, 2, 3]); a1.set_xlabel("Repeat"); a1.set_ylabel("Runs passed (%)"); a1.set_ylim(0, 105); a1.legend(frameon=False, fontsize=8)
cons = {}
for mode in runs:
    q = collections.defaultdict(list)
    for (i, rp), p in runs[mode].items(): q[i].append(p)
    c = collections.Counter("All 3 pass" if all(v) else ("All 3 fail" if not any(v) else "Mixed") for v in q.values()); cons[mode] = c
order = [("All 3 pass", "#1B7F79"), ("Mixed", "#E1B12C"), ("All 3 fail", "#C0392B")]
for k, (mode, lab) in enumerate((("baseline", "Baseline"), ("mcp", "MCP"))):
    bottom = 0
    for name, col in order:
        n = cons[mode][name]; a2.barh(k, n, left=bottom, color=col, label=name if k == 0 else None)
        if n > 12: a2.text(bottom + n / 2, k, str(n), ha="center", va="center", color="white", fontsize=8)
        bottom += n
a2.set_yticks([0, 1]); a2.set_yticklabels(["Baseline", "MCP"]); a2.set_xlabel("Questions (of 277)"); a2.legend(frameon=False, fontsize=8, ncol=3, loc="upper center", bbox_to_anchor=(0.5, 1.15))
fig.tight_layout(); fig.savefig(os.path.join(OUT, "figure2_spread_across_repeats.png")); plt.close(fig)
print("figures written to", OUT)
