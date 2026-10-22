"""01A-154: optional LLM judge for the key-facts checklist items.

Fills the ``judge_score`` column of a hand-check scoring sheet: for each
sampled answer it sends one request to ClimateGPT with the question, the
answer (and the earlier turn for multi-turn cases) and the checklist items,
and asks for a 0/1/2 score per item as strict JSON. The judge is advisory:
its scores are compared with the human scores (``hand_check agreement``)
before anyone relies on it.

Endpoint policy (corpus API-ACCESS): one request at a time, a pause between
requests, a hard request cap, no retries. The key is read from the
environment (``CLIMATEGPT_API_KEY``) and never written to any file.
``--dry-run`` prints the prompts and sends nothing.

Usage (from the repository root):
    python -m scripts.evaluation.llm_judge --sheet docs/evaluation/01A-154/human-scoring-sheet.csv \
        --out <judged sheet> --dry-run
    CLIMATEGPT_API_KEY=... python -m scripts.evaluation.llm_judge --sheet ... --out ... --max-requests 30
"""

import argparse
import collections
import json
import os
import re
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts.evaluation import hand_check  # noqa: E402

DEFAULT_BASE_URL = "https://models.climategpt.app/v1"
DEFAULT_MODEL = "climategpt4-moe36-int4"
JUDGE_VERSION = "01A-154.judge.1"

SYSTEM = (
    "You are a strict grader for answers about solar and climate data. You score "
    "each checklist item of one answer. Scores: 2 = fully satisfied (fact stated "
    "with its unit or label; for must_not_claim items: the claim is absent); "
    "1 = partly satisfied (number without unit, topic only hinted; for "
    "must_not_claim items: the claim is only hinted or hedged); 0 = missing or "
    "contradicted (for must_not_claim items: the claim is made). Judge only the "
    "text of the answer, not your own knowledge. Reply with JSON only: "
    '{"scores": {"<item_id>": 0|1|2, ...}}'
)


def group_sheet(rows):
    """sample_id -> list of item rows (verdict rows excluded), in order."""
    out = collections.OrderedDict()
    for r in rows:
        if r["item_id"] == hand_check.VERDICT_ROW:
            continue
        out.setdefault(r["sample_id"], []).append(r)
    return out


def build_messages(item_rows):
    first = item_rows[0]
    lines = ["Question: " + first["question"]]
    if first["earlier_answer"]:
        lines.append("Earlier answer (turn 1):\n" + first["earlier_answer"])
    lines.append("Answer to grade (final turn):\n" + first["answer"])
    lines.append("Checklist items:")
    for r in item_rows:
        turn = " [applies to the earlier answer]" if r["turn"] == "earlier" else ""
        lines.append(
            "- %s (%s)%s: %s" % (r["item_id"], r["item_type"], turn, r["item_text"])
        )
    return [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": "\n\n".join(lines)},
    ]


_JSON = re.compile(r"\{[\s\S]*\}")


def parse_scores(content, item_ids):
    """Strict parse: returns {item_id: 0|1|2}; invalid or missing ids are dropped."""
    match = _JSON.search(content or "")
    if not match:
        return {}
    try:
        data = json.loads(match.group(0))
    except ValueError:
        return {}
    scores = data.get("scores", data) if isinstance(data, dict) else {}
    out = {}
    for item_id in item_ids:
        value = scores.get(item_id) if isinstance(scores, dict) else None
        if (
            isinstance(value, (int, float))
            and int(value) in (0, 1, 2)
            and int(value) == value
        ):
            out[item_id] = int(value)
    return out


class Endpoint:
    """One request at a time, a pause between requests and a hard cap."""

    def __init__(self, base_url, model, api_key, max_requests, pause, timeout=90):
        self.base_url, self.model, self.api_key = base_url.rstrip("/"), model, api_key
        self.max_requests, self.pause, self.timeout = max_requests, pause, timeout
        self.sent = 0

    def __call__(self, messages):
        if self.sent >= self.max_requests:
            raise RuntimeError("request cap reached")
        if self.sent:
            time.sleep(self.pause)
        self.sent += 1
        body = json.dumps(
            {
                "model": self.model,
                "messages": messages,
                # The model reasons first (reasoning_content); 512 or 2048
                # tokens end mid-reasoning with an empty content.
                "max_tokens": 8192,
                "temperature": 0,
            }
        ).encode()
        req = urllib.request.Request(
            self.base_url + "/chat/completions",
            data=body,
            headers={
                "Content-Type": "application/json",
                "Authorization": "Bearer " + self.api_key,
                # Cloudflare rejects the default Python-urllib agent (error 1010).
                "User-Agent": "TeamAuroraLLMJudge/" + JUDGE_VERSION,
            },
        )
        with urllib.request.urlopen(
            req, timeout=self.timeout
        ) as resp:  # noqa: S310 (fixed https host)
            data = json.loads(resp.read().decode())
        return (data["choices"][0]["message"].get("content") or "").strip()


def judge(rows, client, max_requests):
    """Fill judge_score in ``rows`` (in place). ``client(messages) -> content``."""
    log = []
    for n, (sample_id, items) in enumerate(group_sheet(rows).items()):
        if n >= max_requests:
            log.append({"sample_id": sample_id, "status": "skipped_request_cap"})
            continue
        try:
            content = client(build_messages(items))
        except Exception as exc:  # recorded, not retried
            log.append(
                {"sample_id": sample_id, "status": "error", "error": type(exc).__name__}
            )
            break
        scores = parse_scores(content, [r["item_id"] for r in items])
        for r in items:
            r["judge_score"] = scores.get(r["item_id"], "")
        log.append(
            {
                "sample_id": sample_id,
                "status": "ok",
                "scored": len(scores),
                "items": len(items),
            }
        )
    return log


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--sheet", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--max-requests", type=int, default=30)
    parser.add_argument("--pause", type=float, default=2.0)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    rows = hand_check.read_sheet(args.sheet)
    if args.dry_run:
        for sample_id, items in group_sheet(rows).items():
            print("=== %s (%d items)" % (sample_id, len(items)))
            print(build_messages(items)[1]["content"][:600])
        return 0
    key = os.environ.get("CLIMATEGPT_API_KEY")
    if not key:
        print("CLIMATEGPT_API_KEY is not set", file=sys.stderr)
        return 2
    client = Endpoint(
        os.environ.get("CLIMATEGPT_BASE_URL", DEFAULT_BASE_URL),
        os.environ.get("CLIMATEGPT_MODEL", DEFAULT_MODEL),
        key,
        args.max_requests,
        args.pause,
    )
    log = judge(rows, client, args.max_requests)
    hand_check.write_sheet(rows, args.out)
    Path(args.out).with_suffix(".log.json").write_text(
        json.dumps(
            {"judge_version": JUDGE_VERSION, "requests": client.sent, "log": log},
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    print("%d requests; sheet -> %s" % (client.sent, args.out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
