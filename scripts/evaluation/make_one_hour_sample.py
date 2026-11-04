"""Draw (or check) the one-hour evaluation sample of 01A-222 from the frozen question bank.

The sample is: every multi-turn case, every case expected to end in an error or in
unavailable data, the rest drawn within each category (declines and other cases drawn
separately, with 6 extra declines), spread over difficulty.
A repeat panel of 24 of these questions is fixed as well.

It reads the question bank only. It never reads a campaign result.
Ordering inside every stratum uses SHA-256 of "<seed>:<bank_id>", so no random
number generator (and no Python version) can change the result.

  python3 -m scripts.evaluation.make_one_hour_sample            # write the manifest
  python3 -m scripts.evaluation.make_one_hour_sample --check    # recompute and compare
"""
import argparse
import collections
import csv
import datetime
import hashlib
import json
import math
import os
import sys

BANK = "docs/testing/01A-151-question-generation/question_bank.csv"
OUT_DIR = "docs/evaluation/01A-222"
SEED = 20261103
TARGET = {"A": 13, "B": 11, "C": 9, "D": 11, "E": 10, "F": 9, "G": 15, "H": 18}   # sum 96
PANEL_SIZE = 24
PANEL_MULTI = 4          # multi-turn cases in the repeat panel
PANEL_BOUNDARY = 2       # error or unavailable cases in the repeat panel
PANEL_DECLINE = 2        # cases that should be declined, in the repeat panel
EXTRA_DECLINES = 6       # extra "should decline" cases (Matthew, 3 Nov)
SAMPLE_SIZE = 102
DIFFS = ["easy", "intermediate", "challenging"]
BOUNDARY = ("error", "unavailable")


def key(salt, bank_id):
    return hashlib.sha256(f"{salt}:{bank_id}".encode()).hexdigest()


def largest_remainder(total, sizes):
    """Split `total` over strata in proportion to `sizes`, never above a stratum's size."""
    n = sum(sizes.values())
    if total >= n:
        return dict(sizes)
    raw = {s: total * v / n for s, v in sizes.items()}
    base = {s: min(int(math.floor(r)), sizes[s]) for s, r in raw.items()}
    left = total - sum(base.values())
    order = sorted(sizes, key=lambda s: (-(raw[s] - base[s]), s))
    i = 0
    while left > 0 and i < 10 * len(order):
        s = order[i % len(order)]
        if base[s] < sizes[s]:
            base[s] += 1
            left -= 1
        i += 1
    return base


def user_turns(row):
    h = row["history"].strip()
    return 1 + (len(json.loads(h)) if h else 0)


def systematic(pool, n, salt, label):
    """Systematic draw of n from a stratum, ordered by difficulty then by hash.

    Spreads the draw evenly over difficulty. Every case has inclusion probability n / len(pool).
    """
    order = sorted(pool, key=lambda r: (DIFFS.index(r["difficulty"]), key(salt, r["bank_id"])))
    if n <= 0:
        return []
    if n >= len(order):
        return order
    step = len(order) / n
    start = int(key(salt, "start:" + label)[:8], 16) / 0xFFFFFFFF * step
    return [order[int(start + j * step)] for j in range(n)]


def build(bank_path):
    raw = open(bank_path, "rb").read()
    rows = list(csv.DictReader(open(bank_path, newline="", encoding="utf-8")))
    assert len(rows) == 277, len(rows)
    by_id = {r["bank_id"]: r for r in rows}
    excluded = sorted(r["bank_id"] for r in rows if r["expected_status"].startswith("to be fixed"))
    eligible = [r for r in rows if r["bank_id"] not in excluded]
    multi = sorted(r["bank_id"] for r in eligible if r["history"].strip())
    boundary = sorted(r["bank_id"] for r in eligible if r["expected_status"] in BOUNDARY)
    assert len(multi) == 14 and len(boundary) == 9 and len(excluded) == 3, (len(multi), len(boundary), len(excluded))
    census = sorted(set(multi) | set(boundary))
    chosen = {}
    for i in census:
        kind = "multi-turn" if i in multi else "boundary-status"
        chosen[i] = (f"census:{kind}:{by_id[i]['category_id']}", 1.0)

    # how many of each category's draw are declines: the proportional share, plus the extra declines
    pools = {}
    base = {}
    for c in sorted(TARGET):
        pool = [r for r in eligible if r["category_id"] == c and r["bank_id"] not in census]
        U = [r for r in pool if r["expected_status"] == "unsupported"]
        R = [r for r in pool if r["expected_status"] != "unsupported"]
        need = TARGET[c] - sum(1 for r in eligible if r["category_id"] == c and r["bank_id"] in census)
        b = largest_remainder(need, {"U": len(U), "R": len(R)})
        pools[c] = (U, R)
        base[c] = b
    room = {c: len(pools[c][0]) - base[c].get("U", 0) for c in pools}
    extra = largest_remainder(EXTRA_DECLINES, {c: v for c, v in room.items() if v > 0})
    strata = []
    for c in sorted(TARGET):
        U, R = pools[c]
        nu = base[c].get("U", 0) + extra.get(c, 0)
        nr = base[c].get("R", 0)
        # every non-empty stratum is represented (at least one case), taking the place from the larger stratum
        if U and nu == 0 and nr > 1:
            nu, nr = 1, nr - 1
        if R and nr == 0 and nu > 1:
            nr, nu = 1, nu - 1
        for label, pool, k in ((f"{c}/decline", U, nu), (f"{c}/other", R, nr)):
            for r in systematic(pool, k, SEED, label):
                chosen[r["bank_id"]] = (label, k / len(pool))
            strata.append({"stratum": label, "pool": len(pool), "sampled": k,
                           "inclusion_probability": round(k / len(pool), 4) if pool else None})
        strata.append({"stratum": f"census:{c}", "pool": sum(1 for i in census if by_id[i]["category_id"] == c),
                       "sampled": sum(1 for i in census if by_id[i]["category_id"] == c), "inclusion_probability": 1.0})
    sample = sorted(chosen)
    assert len(sample) == SAMPLE_SIZE, len(sample)

    # repeat panel: 4 multi-turn + 2 error/unavailable + 2 declines + the rest spread over the categories
    panel = set(sorted(multi, key=lambda i: key(SEED + 1, i))[:PANEL_MULTI])
    panel |= set(sorted(boundary, key=lambda i: key(SEED + 1, i))[:PANEL_BOUNDARY])
    declines = [i for i in sample if by_id[i]["expected_status"] == "unsupported"]
    panel |= set(sorted(declines, key=lambda i: key(SEED + 1, i))[:PANEL_DECLINE])
    rest = [i for i in sample if i not in census and by_id[i]["expected_status"] != "unsupported"]
    cat_alloc = largest_remainder(PANEL_SIZE - len(panel), dict(collections.Counter(by_id[i]["category_id"] for i in rest)))
    for c in sorted(cat_alloc):
        cand = sorted((i for i in rest if by_id[i]["category_id"] == c), key=lambda i: key(SEED + 2, i))
        panel |= set(cand[:cat_alloc[c]])
    panel = sorted(panel)
    assert len(panel) == PANEL_SIZE and set(panel) <= set(sample), len(panel)

    cases = []
    for i in sample:
        r = by_id[i]
        stratum, p = chosen[i]
        cases.append({"bank_id": i, "category_id": r["category_id"], "difficulty": r["difficulty"],
                      "has_history": bool(r["history"].strip()), "user_turns": user_turns(r),
                      "expected_status": r["expected_status"], "sources": r["sources"],
                      "relative_date": r["relative_date"], "has_answer_spec": bool(r["answer_spec"].strip()),
                      "stratum": stratum, "inclusion_probability": round(p, 6), "weight": round(1 / p, 4),
                      "in_repeat_panel": i in panel})

    def cov(field):
        full = collections.Counter(r[field] for r in rows)
        samp = collections.Counter(by_id[i][field] for i in sample)
        return {k: {"bank": full[k], "sample": samp.get(k, 0)} for k in sorted(full)}
    coverage = {f: cov(f) for f in ("category_id", "difficulty", "expected_status", "sources", "relative_date")}
    return {
        "card": "01A-222",
        "purpose": "One-hour evaluation sample: 102 paired questions and a 24-question MCP repeat panel",
        "variant": "census of multi-turn and boundary-status cases, plus 6 extra declines (option B, reviewed by Matthew)",
        "inputs_read": ["question_bank.csv (no campaign result was read)"],
        "bank_sha256": hashlib.sha256(raw).hexdigest(), "bank_rows": len(rows), "seed": SEED,
        "excluded_waiting_on_fix": excluded, "eligible_questions": len(eligible),
        "census_multi_turn": multi, "census_boundary_status": boundary,
        "method": ("Not eligible: the 3 cases waiting on a fix or decision (B067, B085, B090). Census of the 14 multi-turn cases and of "
                   "the 9 cases expected to end in an error or unavailable data. The others are drawn within each category "
                   "(target A13 B11 C9 D11 E10 F9 G15 H18 before the extra declines; census cases count toward their category), "
                   "separately for declines (expected status unsupported) and the rest, with 6 extra declines spread over the categories "
                   "in proportion to their decline pool. Each stratum is drawn systematically from the cases ordered by difficulty and then "
                   "by SHA-256(seed:bank_id), so difficulty is spread evenly and every case has inclusion probability n/N. "
                   "Repeat panel: 4 multi-turn (lowest SHA-256(seed+1:id)), 2 error/unavailable, 2 declines, and 16 others spread over "
                   "the categories in proportion (lowest SHA-256(seed+2:id))."),
        "sample_size": len(sample), "panel_size": len(panel), "user_turns_sample": sum(c["user_turns"] for c in cases),
        "user_turns_panel": sum(c["user_turns"] for c in cases if c["in_repeat_panel"]),
        "sample_ids": sample, "repeat_panel_ids": panel, "strata": strata, "coverage": coverage, "cases": cases}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bank", default=BANK)
    ap.add_argument("--out-dir", default=OUT_DIR)
    ap.add_argument("--check", action="store_true", help="recompute and compare with the committed manifest")
    a = ap.parse_args()
    m = build(a.bank)
    path = os.path.join(a.out_dir, "manifest.json")
    if a.check:
        old = json.load(open(path, encoding="utf-8"))
        same = all(old.get(k) == v for k, v in m.items())  # every field except created_utc
        with open(os.path.join(a.out_dir, "sample.csv"), newline="", encoding="utf-8") as f:
            same = same and list(csv.DictReader(f)) == [{k: str(v) for k, v in c.items()} for c in m["cases"]]
        print("manifest matches the question bank and the seed" if same else "MISMATCH: manifest differs")
        sys.exit(0 if same else 1)
    m["created_utc"] = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    os.makedirs(a.out_dir, exist_ok=True)
    text = json.dumps(m, indent=1, ensure_ascii=False, sort_keys=True) + "\n"
    open(path, "w", encoding="utf-8").write(text)
    with open(os.path.join(a.out_dir, "sample.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=sorted(m["cases"][0]), lineterminator="\n")
        w.writeheader()
        w.writerows(m["cases"])
    print("sample", m["sample_size"], "panel", m["panel_size"], "manifest sha256", hashlib.sha256(text.encode()).hexdigest())


if __name__ == "__main__":
    main()
