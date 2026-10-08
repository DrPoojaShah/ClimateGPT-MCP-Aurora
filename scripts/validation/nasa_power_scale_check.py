"""01A-109: check that a run configuration works at full size, without the network.

Runs the real update workflow with the parameters, places and start date of a
configuration file, but against a local stand-in for the NASA POWER API. It
reports the number of requests, the rows stored, the time, the peak memory and
the disk used by an initial load, a normal daily run and a refresh run.

The store is written to a temporary folder and deleted afterwards. A full
2001-to-today load needs about 3 GB of memory and 1 GB of temporary disk.

Usage (from the repository root):
    python scripts/validation/nasa_power_scale_check.py --out result.json
"""

import argparse
import json
import resource
import sys
import tempfile
import time
import urllib.parse
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from src.preprocessing import nasa_power_update as npu  # noqa: E402

DEFAULT_CONFIG = ROOT / "config" / "nasa_power_sprint3.json"
# days each parameter is published behind "today" (measured in 01A-99)
LAG_DAYS = {
    "CLOUD_AMT": 95,
    "ALLSKY_SFC_SW_DNI": 95,
    "ALLSKY_SFC_SW_DIFF": 95,
    "ALLSKY_KT": 95,
    "ALLSKY_SFC_PAR_TOT": 95,
    "ALLSKY_SFC_SW_DWN": 5,
    "CLRSKY_SFC_SW_DWN": 5,
}


class StandInApi:
    """Answers the workflow's URLs with valid daily responses."""

    def __init__(self, today):
        self.today = today

    def __call__(self, url):
        query = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
        lat, lon = float(query["latitude"][0]), float(query["longitude"][0])
        start = npu.parse_ymd(query["start"][0])
        end = npu.parse_ymd(query["end"][0])
        names = query["parameters"][0].split(",")
        days = [start + timedelta(days=i) for i in range((end - start).days + 1)]
        values = {}
        for name in names:
            low, high = npu.PARAMETERS[name][4]
            typical = low + (high - low) * 0.3
            last = self.today - timedelta(days=LAG_DAYS.get(name, 3))
            values[name] = {
                npu.ymd(d): (
                    round(typical + d.day / 100, 4) if d <= last else npu.FILL_VALUE
                )
                for d in days
            }
        payload = {
            "type": "Feature",
            "geometry": {
                "type": "Point",
                "coordinates": [round(lon, 3), round(lat, 3), 100.0],
            },
            "properties": {"parameter": values},
            "header": {
                "api": {"version": "v2.10.0"},
                "sources": ["SYN1DEG", "MERRA2"],
                "fill_value": npu.FILL_VALUE,
                "time_standard": npu.TIME_STANDARD,
                "start": query["start"][0],
                "end": query["end"][0],
            },
            "parameters": {n: {"units": npu.PARAMETERS[n][1]} for n in names},
        }
        return 200, json.dumps(payload).encode()


def peak_memory_mb():
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    # macOS reports bytes, Linux reports kilobytes
    return round(peak / (1024 * 1024 if sys.platform == "darwin" else 1024))


def measure(label, store, api, settings, **kwargs):
    started = time.time()
    record = npu.run_update(
        store=store,
        places_file=settings["places"],
        parameters=settings["parameters"],
        fetch=api,
        pause=0,
        **kwargs,
    )
    versions = list(Path(store).glob("versions/*/*.csv"))
    counts = record.get("counts", {})
    return {
        "run": label,
        "outcome": record["outcome"],
        "requests": len(record["requests"]),
        "requested_range": record.get("requested_range"),
        "rows_in_dataset": record.get("dataset_rows"),
        "new_rows": counts.get("new"),
        "duplicates_skipped": counts.get("duplicates_skipped"),
        "not_yet_published": counts.get("not_yet_published"),
        "versions_removed": len(record.get("versions_removed", [])),
        "versions_on_disk": len(versions),
        "disk_mb": round(sum(v.stat().st_size for v in versions) / 1e6),
        "seconds_without_network": round(time.time() - started),
        "peak_memory_mb_so_far": peak_memory_mb(),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--today", type=npu.parse_ymd, default=date(2026, 10, 7))
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)

    settings = npu.load_config(args.config)
    keep = settings.get("keep_versions")
    api = StandInApi(args.today)
    runs = []
    with tempfile.TemporaryDirectory() as folder:
        store = Path(folder) / "store"
        first = settings["initial_start"]
        day = args.today - timedelta(days=1)
        runs.append(
            measure(
                "initial load",
                store,
                api,
                settings,
                initial_start=first,
                end=day,
                keep_versions=keep,
            )
        )
        for label, refresh in (("daily run", 0), ("weekly refresh run", 120)):
            api.today += timedelta(days=1)
            day += timedelta(days=1)
            runs.append(
                measure(
                    label,
                    store,
                    api,
                    settings,
                    end=day,
                    refresh_days=refresh,
                    keep_versions=keep,
                )
            )
    result = {
        "task": "01A-109 - scale check of the NASA POWER run configuration",
        "configuration": str(args.config.resolve().relative_to(ROOT)),
        "api": "local stand-in (no network); real workflow code",
        "places": len(npu.read_places(settings["places"])),
        "parameters": settings["parameters"],
        "initial_start": settings["initial_start"].isoformat(),
        "simulated_today": args.today.isoformat(),
        "keep_versions": keep,
        "runs": runs,
    }
    args.out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))
    return 0 if all(r["outcome"] == "published" for r in runs) else 1


if __name__ == "__main__":
    sys.exit(main())
