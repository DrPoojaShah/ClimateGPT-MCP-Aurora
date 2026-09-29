"""Validate a JSON candidate against byte manifests and independent PVOUT references.

The handoff is reviewer input, not generated evidence of pipeline execution.
Only explicit record IDs pair records; no positional or fuzzy place matching.
"""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

from src.schema.output_record import SCHEMA_VERSION, validate_record
from src.validation.processed_contract import compare_record


def _digest(data):
    return hashlib.sha256(data).hexdigest()


def _object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def _read(path):
    data = Path(path).read_bytes()
    return data, json.loads(data, object_pairs_hook=_object)


def validate_handoff(root, manifest_path, handoff_path, reference_path, source_path):
    """Return a serializable report; never modify candidate files.

    JSON artifact: list of records or {"records": [...]}. Manifest follows
    01A-79 files/file/sha256/bytes. Handoff describes dataset_version,
    pipeline_commit, generation_command, artifact and a bindings list containing
    record_id, reference (place or bbox name), provenance, optional labels.
    labels is an explicit producer spelling map for source_product/variable_name;
    all numeric, spatial and temporal comparisons remain strict.
    """
    errors = []
    report = {"passed": False, "errors": errors, "compared": 0, "hashes": {}}
    try:
        manifest_bytes, manifest = _read(manifest_path)
        handoff_bytes, handoff = _read(handoff_path)
        reference_bytes, evidence = _read(reference_path)
        source_bytes, source = _read(source_path)
        for name, data in (
            ("manifest", manifest_bytes),
            ("handoff", handoff_bytes),
            ("reference", reference_bytes),
            ("source_manifest", source_bytes),
        ):
            report["hashes"][name] = _digest(data)
        expected_source = evidence["input_hashes"]["docs/provenance/gsa_manifest.json"]
        if _digest(source_bytes) != expected_source:
            errors.append("source manifest bytes differ from independent reference")
        for field in ("dataset_version", "pipeline_commit", "generation_command"):
            if not isinstance(handoff.get(field), str) or not handoff[field].strip():
                errors.append(f"handoff.{field}: nonempty declaration required")
        for field in ("pipeline_commit", "dataset_version", "generation_command"):
            if handoff.get(field) != manifest.get(field):
                errors.append(f"{field} differs between handoff and manifest")
        name = handoff["artifact"]
        root = Path(root).resolve()
        path = (root / name).resolve()
        if Path(name).is_absolute() or not path.is_relative_to(root):
            raise ValueError("artifact must resolve inside the candidate root")
        matches = [e for e in manifest["files"] if e["file"] == name]
        if len(matches) != 1:
            raise ValueError("artifact requires exactly one manifest entry")
        artifact_bytes, payload = _read(path)
        report["hashes"]["artifact"] = _digest(artifact_bytes)
        entry = matches[0]
        if entry["sha256"] != _digest(artifact_bytes):
            errors.append("artifact SHA256 differs from manifest")
        if type(entry["bytes"]) is not int or entry["bytes"] != len(artifact_bytes):
            errors.append("artifact byte count differs from manifest")
        records = payload.get("records") if isinstance(payload, dict) else payload
        if not isinstance(records, list) or not records:
            raise ValueError("artifact requires a nonempty JSON records list")
        if any(not isinstance(r, dict) for r in records):
            raise ValueError("each record must be an object")
        if entry.get("rows") is not None and (
            type(entry["rows"]) is not int or entry["rows"] != len(records)
        ):
            errors.append("artifact record count differs from manifest")
        ids = [r.get("record_id") for r in records]
        if any(not isinstance(i, str) or not i.strip() for i in ids):
            raise ValueError("each record requires a nonempty record_id")
        for record_id, count in Counter(ids).items():
            if count > 1:
                errors.append(f"duplicate record_id: {record_id}")
        by_id = dict(zip(ids, records))
        points = evidence["references"]
        area = evidence["area_reference"]
        if not isinstance(points, list) or len(points) != 26:
            raise ValueError("evidence requires exactly 26 point references")
        if any("bbox" in r for r in points) or "bbox" not in area:
            raise ValueError("evidence requires point references and one bbox area")
        refs = points + [area]
        names = [r.get("place", r.get("name")) for r in refs]
        if any(not isinstance(n, str) or not n.strip() for n in names):
            raise ValueError("evidence requires nonempty reference names")
        if len(set(names)) != 27:
            raise ValueError("evidence requires 27 unique reference names")
        refs = dict(zip(names, refs))
        bindings = handoff["bindings"]
        if not isinstance(bindings, list):
            raise ValueError("bindings must be a list")
        bound_ids = [b["record_id"] for b in bindings]
        bound_refs = [b["reference"] for b in bindings]
        for field, values in (("record_id", bound_ids), ("reference", bound_refs)):
            if any(not isinstance(v, str) for v in values):
                raise ValueError(f"binding {field} must be a string")
            for value, count in Counter(values).items():
                if count > 1:
                    errors.append(f"duplicate binding {field}: {value}")
        for value in sorted(set(refs) - set(bound_refs)):
            errors.append(f"missing reference binding: {value}")
        for value in sorted(set(bound_refs) - set(refs)):
            errors.append(f"unknown reference binding: {value}")
        for value in sorted(set(ids) - set(bound_ids)):
            errors.append(f"unpaired candidate record: {value}")
        for value in sorted(set(bound_ids) - set(ids)):
            errors.append(f"missing candidate record: {value}")
        for binding in bindings:
            record_id, ref_name = binding["record_id"], binding["reference"]
            if record_id not in by_id or ref_name not in refs:
                continue
            record = dict(by_id[record_id])
            if record.get("schema_version") != SCHEMA_VERSION:
                errors.append(f"{record_id}: unsupported schema_version")
            ref = refs[ref_name]
            errors.extend(f"{record_id}: schema: {e}" for e in validate_record(record))
            if record.get("dataset_version") != handoff.get("dataset_version"):
                errors.append(f"{record_id}: dataset_version differs from handoff")
            labels = binding.get("labels", {})
            if not isinstance(labels, dict) or set(labels) - {
                "source_product",
                "variable_name",
            }:
                raise ValueError("labels may map only source_product and variable_name")
            canonical = {
                "source_product": ref["source_product"],
                "variable_name": (
                    "PV power potential, mean over Virginia bounding box"
                    if "bbox" in ref
                    else f"PV power potential ({ref['place']})"
                ),
            }
            for field, producer_label in labels.items():
                if not isinstance(producer_label, str) or not producer_label.strip():
                    raise ValueError("producer labels must be nonempty strings")
                if record.get(field) != producer_label:
                    errors.append(f"{record_id}: declared producer {field} differs")
                else:
                    record[field] = canonical[field]
            if source["layers"]["PVOUT_LTAy"]["sha256"] != ref["source_archive_sha256"]:
                errors.append(f"{record_id}: source archive differs from reference")
            errors.extend(
                f"{record_id}: {e}"
                for e in compare_record(record, ref, binding["provenance"])
            )
            report["compared"] += 1
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        errors.append(f"invalid handoff: {exc}")
    report["passed"] = not errors
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("root", "manifest", "handoff", "reference", "source"):
        parser.add_argument(f"--{arg}", required=True, type=Path)
    args = parser.parse_args()
    report = validate_handoff(
        args.root, args.manifest, args.handoff, args.reference, args.source
    )
    print(json.dumps(report, indent=2))
    raise SystemExit(0 if report["passed"] else 1)


if __name__ == "__main__":
    main()
