import json
import os
import pathlib
import sys
import time
import urllib.request

KEY = os.environ["OPENROUTER_API_KEY"]
URL = "https://openrouter.ai/api/v1/chat/completions"
RUNS = [
    ("qwen/qwen3.6-35b-a3b", "parasail/fp8"),
    ("deepseek/deepseek-v4.1-flash", "inference-net/fp8"),
]
TOOL = {
    "type": "function",
    "function": {
        "name": "get_emissions",
        "description": "Return annual CO2 emissions for a country and year.",
        "parameters": {
            "type": "object",
            "properties": {"country": {"type": "string"}, "year": {"type": "integer"}},
            "required": ["country", "year"],
        },
    },
}
MSG = [
    {
        "role": "user",
        "content": "Call the get_emissions tool for Germany in 2020. Do not answer in text.",
    }
]
out = pathlib.Path.home() / "or209" / "results3.json"
if out.exists():
    sys.exit("results3.json exists - refusing to repeat a paid call")
res = []
for model, prov in RUNS:
    body = {
        "model": model,
        "messages": MSG,
        "tools": [TOOL],
        "tool_choice": "auto",
        "max_tokens": 2048,
        "provider": {"order": [prov], "allow_fallbacks": False},
        "usage": {"include": True},
    }
    req = urllib.request.Request(
        URL,
        json.dumps(body).encode(),
        {"Authorization": "Bearer " + KEY, "Content-Type": "application/json"},
    )
    t = time.time()
    try:
        r = json.load(urllib.request.urlopen(req, timeout=120))
        err = None
    except urllib.error.HTTPError as e:
        r = {}
        err = f"HTTP {e.code}: {e.read()[:300].decode(errors=chr(39)*0+"replace")}"
    lat = round(time.time() - t, 2)
    ch = (r.get("choices") or [{}])[0]
    tc = (ch.get("message") or {}).get("tool_calls") or []
    res.append(
        {
            "model": model,
            "requested_provider": prov,
            "served_provider": r.get("provider"),
            "served_model": r.get("model"),
            "latency_s": lat,
            "finish_reason": ch.get("finish_reason"),
            "tool_call_ok": bool(tc) and tc[0]["function"]["name"] == "get_emissions",
            "tool_call": tc[0]["function"] if tc else None,
            "usage": r.get("usage"),
            "error": err,
        }
    )
out.write_text(json.dumps(res, indent=2))
print(out.read_text())
