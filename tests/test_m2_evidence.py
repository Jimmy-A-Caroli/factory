"""Prevent premature promotion and drift between M2 records."""
from pathlib import Path
import yaml


def read(path):
    return yaml.safe_load(Path(path).read_text())


def test_m2_evidence_and_policy():
    plan = read("workflow/m2-prompt.yaml")
    gate = read(plan["entry"]["evidence"])
    report = read(plan["assessment"]["target"])
    task = next(t for t in read("workflow/tasks.yaml")["tasks"] if t["id"] == "m2")
    assert gate["decision"] == "approved" and gate["id"] == "M2-A"
    assert report["base_sha"] == gate["revision"] == plan["context"]["dev"]
    assert report["issue"] == task["issue"] == plan["issue"]
    assert {row["id"] for row in report["assessment"]} == set(plan["work"]) | set(plan["acceptance"])
    for row in report["assessment"]:
        assert row["result"] in plan["assessment"]["results"]
        assert row["observed"] and all(Path(f).is_file() for f in row["evidence"])
    registry = read("workflow/registry.yaml")
    assert registry["identity"]["execution"] == plan["checkpoint"]["key"]
    assert registry["recovery"]["recovery_point_hours"] == 24
    assert registry["recovery"]["recovery_time_hours"] == 4
    if task["state"] == "done":
        decision = read(report["acceptance_record"])
        assert decision["id"] == "M2-B" and decision["decision"] == "approved"
