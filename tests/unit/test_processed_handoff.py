"""Synthetic files exercise the handoff gate, never claim production evidence."""

import hashlib
import json
from pathlib import Path

import pytest

from src.schema.output_record import FIELDS, SCHEMA_VERSION
from src.validation.processed_handoff import validate_handoff
from tests.unit.test_processed_contract import EVIDENCE, submission

ROOT = Path(__file__).parents[2]


@pytest.fixture
def candidate(tmp_path):
    records, bindings = [], []
    for i, ref in enumerate(EVIDENCE["references"] + [EVIDENCE["area_reference"]]):
        record, provenance = submission(ref)
        record = {**dict.fromkeys(FIELDS), **record, "schema_version": SCHEMA_VERSION}
        record["record_id"] = f"synthetic-{i}"
        records.append(record)
        bindings.append(
            {
                "record_id": record["record_id"],
                "reference": ref.get("place", ref.get("name")),
                "provenance": provenance,
            }
        )
    handoff = {
        "artifact": "candidate.json",
        "dataset_version": "synthetic-submission",
        "pipeline_commit": "synthetic-test-only",
        "generation_command": "synthetic fixture; not a pipeline run",
        "bindings": bindings,
    }
    manifest = {
        key: handoff[key]
        for key in ("pipeline_commit", "dataset_version", "generation_command")
    }
    manifest["files"] = []

    def run(mutate=None, *, rehash=True, source_path=None, reference_path=None):
        data = json.dumps(records).encode()
        entry = {
            "file": "candidate.json",
            "sha256": hashlib.sha256(data).hexdigest(),
            "bytes": len(data),
        }
        manifest["files"] = [entry]
        if mutate:
            mutate(records, handoff, manifest)
        data = json.dumps(records).encode()
        if rehash:
            entry.update(sha256=hashlib.sha256(data).hexdigest(), bytes=len(data))
        (tmp_path / "candidate.json").write_bytes(data)
        (tmp_path / "manifest.json").write_text(json.dumps(manifest))
        (tmp_path / "handoff.json").write_text(json.dumps(handoff))
        return validate_handoff(
            tmp_path,
            tmp_path / "manifest.json",
            tmp_path / "handoff.json",
            reference_path or ROOT / "docs/validation/01A-78/reference.json",
            source_path or ROOT / "docs/provenance/gsa_manifest.json",
        )

    return run


def test_complete_synthetic_candidate_passes(candidate):
    report = candidate()
    assert report["passed"], report["errors"]
    assert report["compared"] == 27
    assert set(report["hashes"]) == {
        "artifact",
        "manifest",
        "handoff",
        "reference",
        "source_manifest",
    }


@pytest.mark.parametrize(
    "mutation, expected",
    [
        (lambda r, h, m: r.pop(), "missing candidate record"),
        (lambda r, h, m: r.append(r[0]), "duplicate record_id"),
        (lambda r, h, m: h["bindings"].pop(), "missing reference binding"),
        (lambda r, h, m: h["bindings"].append(h["bindings"][0]), "duplicate binding"),
        (
            lambda r, h, m: h["bindings"][0].update(reference="unknown"),
            "unknown reference",
        ),
        (lambda r, h, m: h["bindings"].pop(0), "unpaired candidate"),
        (
            lambda r, h, m: m["files"].append(m["files"][0]),
            "exactly one manifest entry",
        ),
        (
            lambda r, h, m: h.update(artifact="../escape.json"),
            "inside the candidate root",
        ),
        (lambda r, h, m: h.update(pipeline_commit="other"), "pipeline_commit differs"),
        (lambda r, h, m: h.update(generation_command=""), "generation_command"),
        (lambda r, h, m: r[0].update(dataset_version="wrong"), "dataset_version"),
        (lambda r, h, m: r[0].update(value=99), "record.value"),
        (lambda r, h, m: r[0].pop("retrieved_at"), "schema: missing field"),
        (
            lambda r, h, m: h["bindings"][0]["provenance"].update(
                source_archive_sha256="bad"
            ),
            "source_archive_sha256",
        ),
        (
            lambda r, h, m: h["bindings"][0].update(labels={"unit": "wrong"}),
            "labels may map only",
        ),
    ],
)
def test_rejects_incomplete_or_corrupted_candidate(candidate, mutation, expected):
    report = candidate(mutation)
    assert not report["passed"]
    assert any(expected in e for e in report["errors"]), report


def test_byte_tampering_fails_even_when_difference_within_value_tolerance(candidate):
    report = candidate(
        lambda r, h, m: r[0].update(value=r[0]["value"] + 1e-8), rehash=False
    )
    assert not report["passed"]
    assert any("SHA256" in e for e in report["errors"])


def test_explicit_producer_labels_do_not_relax_values(candidate):
    def aliases(records, handoff, manifest):
        records[0].update(
            source_product="producer-annual-pvout", variable_name="PVOUT Richmond"
        )
        handoff["bindings"][0]["labels"] = {
            field: records[0][field] for field in ("source_product", "variable_name")
        }

    assert candidate(aliases)["passed"]
    report = candidate(lambda r, h, m: r[0].update(value=99))
    assert not report["passed"]


def test_unmapped_producer_label_is_rejected(candidate):
    assert not candidate(
        lambda r, h, m: r[0].update(source_product="producer-annual-pvout")
    )["passed"]


def test_corrupted_or_missing_json_is_reported(tmp_path):
    args = [tmp_path] + [tmp_path / "missing.json"] * 4
    assert not validate_handoff(*args)["passed"]
    args[1].write_text('{"files": [], "files": []}')
    assert "duplicate JSON key" in validate_handoff(*args)["errors"][0]


def test_source_manifest_bytes_must_match_independent_evidence(candidate, tmp_path):
    source = tmp_path / "source.json"
    source.write_bytes(
        (ROOT / "docs/provenance/gsa_manifest.json").read_bytes() + b"\n"
    )
    report = candidate(source_path=source)
    assert not report["passed"]
    assert any("source manifest bytes" in e for e in report["errors"])


def test_pairing_does_not_hide_wrong_coordinates(candidate):
    def swap(records, handoff, manifest):
        first, second = handoff["bindings"][:2]
        first["record_id"], second["record_id"] = (
            second["record_id"],
            first["record_id"],
        )

    report = candidate(swap)
    assert not report["passed"]
    assert any("query_lat" in e for e in report["errors"])


def test_nodata_is_never_replaced_by_zero(candidate):
    def corrupt(records, handoff, manifest):
        next(r for r in records if r["value"] is None)["value"] = 0

    report = candidate(corrupt)
    assert not report["passed"]
    assert any("record.value" in e for e in report["errors"])


@pytest.mark.parametrize(
    "field,value,expected",
    [
        ("bytes", -1, "byte count"),
        ("rows", 26, "record count"),
        ("rows", True, "record count"),
    ],
)
def test_manifest_counts_are_checked(candidate, field, value, expected):
    report = candidate(
        lambda r, h, m: m["files"][0].update({field: value}), rehash=False
    )
    assert not report["passed"]
    assert any(expected in e for e in report["errors"])


def test_schema_version_must_be_supported(candidate):
    report = candidate(lambda r, h, m: r[0].update(schema_version="future"))
    assert not report["passed"]
    assert any("unsupported schema_version" in e for e in report["errors"])


def test_reference_scope_cannot_shrink_with_candidate(candidate, tmp_path):
    evidence = json.loads(json.dumps(EVIDENCE))
    evidence["references"].pop(0)
    reference = tmp_path / "reference.json"
    reference.write_text(json.dumps(evidence))

    def shrink(records, handoff, manifest):
        records.pop(0)
        handoff["bindings"].pop(0)

    report = candidate(shrink, reference_path=reference)
    assert not report["passed"]
    assert any("exactly 26 point references" in e for e in report["errors"])


def test_duplicate_reference_names_are_rejected(candidate, tmp_path):
    evidence = json.loads(json.dumps(EVIDENCE))
    evidence["references"][1] = evidence["references"][0]
    reference = tmp_path / "reference.json"
    reference.write_text(json.dumps(evidence))
    report = candidate(reference_path=reference)
    assert not report["passed"]
    assert any("unique reference names" in e for e in report["errors"])


@pytest.mark.parametrize("field", ["dataset_version", "generation_command"])
def test_handoff_rejects_conflicting_manifest_declarations(candidate, field):
    report = candidate(
        lambda r, h, m: m.update({field: "different producer declaration"})
    )
    assert not report["passed"]
    assert any(field in e and "differs" in e for e in report["errors"])


@pytest.mark.parametrize(
    "mutation",
    [
        lambda r, h: r[-1].update(area_name="Virginia state polygon"),
        lambda r, h: r[-1].update(weighting="area_weighted"),
        lambda r, h: r[-1].update(area_bbox="0,0,1,1"),
        lambda r, h: h["bindings"][-1]["provenance"].update(
            selection="all intersecting cells"
        ),
    ],
)
def test_full_gate_rejects_unmatched_area_claims(candidate, mutation):
    report = candidate(lambda r, h, m: mutation(r, h))
    assert not report["passed"]
