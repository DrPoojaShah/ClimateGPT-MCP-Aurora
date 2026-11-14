"""AI graders for 01A-172 Campaign 1 flagged runs (AI-graded, extra evidence only).

Usage: python3 grade.py <fable|astra> <input.jsonl> <out_dir> [workers]
Sends batches of runs with the frozen prompt.md to one model and writes
<out_dir>/<model>.jsonl (one line per run) plus raw replies under <out_dir>/raw-<model>/.
Re-running skips run_ids already graded.
"""
import concurrent.futures as cf
import json
import os
import pathlib
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
PROMPT = (HERE / "prompt.md").read_text()
CFG = json.loads((HERE / "models.json").read_text())
BATCH = CFG["batch_size"]
FIELDS = CFG["input_fields"]


def cmd(model):
    if model == "fable":
        return ["claude", "-p", "--model", "claude-fable-5-2", "--effort", "low"]
    return ["codex", "exec", "-m", "gpt-6-astra", "-c", "model_reasoning_effort=low",
            "--skip-git-repo-check", "-s", "read-only", "-o", "{OUT}", "-"]


def call(model, batch, raw_dir, idx):
    text = PROMPT + json.dumps([{k: r[k] for k in FIELDS} for r in batch], ensure_ascii=False)
    empty = tempfile.mkdtemp()  # no project files visible to the grader
    out_file = raw_dir / f"batch-{idx:03d}.txt"
    c = [x.replace("{OUT}", str(out_file)) for x in cmd(model)]
    for attempt in range(3):
        p = subprocess.run(c, input=text, capture_output=True, text=True, cwd=empty, timeout=900)
        reply = out_file.read_text() if model == "astra" and out_file.exists() else p.stdout
        if model == "fable":
            out_file.write_text(reply)
        s, e = reply.find("["), reply.rfind("]")
        try:
            items = json.loads(reply[s:e + 1])
            got = {i["run_id"]: i for i in items if i.get("verdict") in ("pass", "fail")}
            return [got.get(r["run_id"], {"run_id": r["run_id"], "verdict": "error",
                                          "reason": "missing from reply"}) for r in batch]
        except Exception as ex:  # noqa: BLE001
            err = f"unparseable reply (attempt {attempt + 1}): {ex}; rc={p.returncode}"
    return [{"run_id": r["run_id"], "verdict": "error", "reason": err} for r in batch]


def main():
    model, inp, out = sys.argv[1], pathlib.Path(sys.argv[2]), pathlib.Path(sys.argv[3])
    workers = int(sys.argv[4]) if len(sys.argv) > 4 else 4
    rows = [json.loads(line) for line in inp.read_text().splitlines() if line.strip()]
    out.mkdir(parents=True, exist_ok=True)
    raw = out / f"raw-{model}"
    raw.mkdir(exist_ok=True)
    res_path = out / f"{model}.jsonl"
    done = {}
    if res_path.exists():
        for line in res_path.read_text().splitlines():
            d = json.loads(line)
            if d["verdict"] != "error":
                done[d["run_id"]] = d
    batches = [rows[i:i + BATCH] for i in range(0, len(rows), BATCH)]
    todo = [(i, b) for i, b in enumerate(batches) if any(r["run_id"] not in done for r in b)]
    with cf.ThreadPoolExecutor(workers) as ex:
        for res in ex.map(lambda t: call(model, t[1], raw, t[0]), todo):
            for d in res:
                done[d["run_id"]] = d
            print(f"{model}: {len(done)}/{len(rows)}", flush=True)
    with res_path.open("w") as f:
        for r in rows:
            d = done.get(r["run_id"], {"run_id": r["run_id"], "verdict": "error", "reason": "not graded"})
            f.write(json.dumps({**d, "model": model}, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
