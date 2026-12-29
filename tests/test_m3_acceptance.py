"""Tie the M3-B owner decision to the reviewed pilot delivery, before release."""
from pathlib import Path

import yaml


def read(path):
    return yaml.safe_load(Path(path).read_text())


def test_m3_owner_acceptance_and_delivery_revision():
    roadmap = read("workflow/milestones.yaml")
    milestone = next(row for row in roadmap["milestones"] if row["id"] == "M3")
    task = next(row for row in read("workflow/tasks.yaml")["tasks"] if row["id"] == "m3")
    report = read(milestone["assessment"])
    assert milestone["status"] == report["status"] == "Done"
    assert "next_gate" not in milestone and "pending" not in report
    assert (task["state"], task["stage"]) == ("done", "handoff")
    gate = milestone["exit_gate"]
    assert report["gate"] == gate["id"] == "M3-B"
    assert report["acceptance_record"] == gate["record"] in task["memory_refs"]
    decision = read(gate["record"])
    assert decision["decision"] == gate["result"] == report["acceptance"] == "approved"
    assert decision["revision"] == report["integrated_sha"] == "bf2d332b61ffc3ed8194b35bd647e9960cb1b667"
    assert report["reviewed_sha"] == "d97172cdac8b097e40150429d5b6bc5df63a000c"
    assert report["issue"] == task["issue"] == milestone["issue"] in decision["evidence"]
    assert report["verification"] == "https://github.com/Jimmy-A-Caroli/factory/actions/runs/52372810186"
    assert report["verification"] in decision["evidence"]
    assert report["tests_passed"] == decision["tests_passed"] == 350
    assert set(decision["pilots"]) == {"local", "github-private"}
    assert report["private_exercise"]["product_code_started"] is False
    assert len(report["assessment"]) == 7
    assert all(row["result"] == "passed" for row in report["assessment"])
    effort = read("memory/effort/m3.yaml")
    assert effort["actual_minutes"] == task["effort"]["actual"]
    assert effort["measurement"]["savings_percent"] is None
