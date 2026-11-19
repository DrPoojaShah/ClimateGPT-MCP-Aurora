"""Load selected Campaign 2 records from frozen evidence files."""

import json
from pathlib import Path


def _key(record):
    return (record["question_id"], record["mode"], record["repeat"])


def load_selected_steps(run_ids_path: Path, evidence_dir: Path) -> dict:
    selected = json.loads(run_ids_path.read_text(encoding="utf-8"))
    if not isinstance(selected, list) or len(selected) != 87:
        raise SystemExit("Expected exactly 87 selected run identifiers.")

    wanted = [_key(item) for item in selected]
    if len(set(wanted)) != 87:
        raise SystemExit("Selected run identifiers contain duplicates.")

    source_files = sorted(evidence_dir.glob("*-steps.json"))
    if len(source_files) != 4:
        raise SystemExit(
            f"Expected 4 frozen Campaign 2 step files; found {len(source_files)}."
        )

    source_run = None
    source_description = ""
    records = {}
    schemas = None

    for path in source_files:
        data = json.loads(path.read_text(encoding="utf-8"))
        run = data.get("run")
        if not isinstance(run, dict):
            raise SystemExit(f"Missing run metadata in {path}.")

        tools = run.get("tools_sent")
        if not isinstance(tools, list) or not tools:
            raise SystemExit(f"Missing saved tool schemas in {path}.")

        canonical = json.dumps(tools, sort_keys=True, separators=(",", ":"))
        if schemas is None:
            schemas = canonical
            source_run = run
            source_description = data.get("description", "")
        elif canonical != schemas:
            raise SystemExit(
                "Frozen Campaign 2 files have different tool schemas; stopped."
            )

        for record in data.get("records", []):
            key = _key(record)
            if key in wanted:
                if key in records:
                    raise SystemExit(f"Selected run appears in multiple files: {key}")
                if not isinstance(record.get("context"), dict):
                    raise SystemExit(f"Selected run has no saved context: {key}")
                records[key] = record

    missing = [key for key in wanted if key not in records]
    if missing:
        raise SystemExit(
            f"Could not find {len(missing)} selected runs in frozen evidence."
        )

    first = json.loads(source_files[0].read_text(encoding="utf-8"))
    return {
        "schema_version": first.get("schema_version"),
        "description": source_description,
        "run": source_run,
        "records": [records[key] for key in wanted],
    }
