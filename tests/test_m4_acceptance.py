"""Prove the owner decision covers the reviewed M4 delivery and leaves the host stopped."""
from pathlib import Path

import yaml


def read(path):
    return yaml.safe_load(Path(path).read_text())


def test_m4_acceptance_binds_delivery_to_approved_dev():
    milestone = next(m for m in read("workflow/milestones.yaml")["milestones"] if m["id"] == "M4")
    task = next(t for t in read("workflow/tasks.yaml")["tasks"] if t["id"] == "m4")
    report = read(milestone["assessment"])
    gate = milestone["exit_gate"]
    assert report["status"] == milestone["status"] == "Done"
    assert (task["state"], task["stage"]) == ("done", "handoff")
    assert "next_gate" not in milestone and "pending" not in report
    assert gate["id"] == report["gate"] == "M4-B"
    assert gate["record"] == report["acceptance_record"] in task["memory_refs"]
    record = read(gate["record"])
    assert record["decision"] == gate["result"] == report["acceptance"] == "approved"
    assert record["revision"] == report["integrated_sha"] == "a1992ec5a2f0ab9cbb27b9446948ab8dd22b73ac"
    assert report["reviewed_sha"] == "884de21e3b28c70e6ddeb3d01e76884ed8c5c455"
    assert report["integration"]["tree"] == "65287c4d1aa927a280392e317b96fecdea051983"
    assert report["verification"] == "https://github.com/Jimmy-A-Caroli/factory/actions/runs/53036339385"
    assert report["integration"]["pull_request"] in record["evidence"]
    assert report["verification"] in record["evidence"]
    assert report["issue"] == task["issue"] == milestone["issue"] in record["evidence"]
    assert record["tests_passed"] == report["tests_passed"] == 464
    contract = read(milestone["design"])
    rows = report["rows"]
    assert [row["id"] for row in rows] == contract["assessment"]["rows"]
    assert len(rows) == 7 and all(row["result"] == "passed" for row in rows)
    assert {row["candidate_sha"] for row in rows} == {report["candidate_sha"]}
    assert {row["base_sha"] for row in rows} == {report["base_sha"]}
    assert report["candidate_sha"] == report["evidence_binding"]["candidate_sha"]
    assert report["live"]["status"] == "stopped"
    pilot = report["live"]["pilot_reads"]
    assert pilot["personal_removal_seconds"] >= 0
    assert (pilot["ready_transitions"], pilot["ready_after_removal"]) == (1, 0)
    assert pilot["outstanding_changes"] == pilot["product_executions"] == 0
    assert report["live"]["idle_agent_loaded"] is False
    policy = read("workflow/triage.yaml")
    assert not any([policy["enabled"], policy["writes"], policy["timer"]["enabled"]])
    assert not policy["repositories"]
    effort = read("memory/effort/m4.yaml")
    assert effort["actual_minutes"] == task["effort"]["actual"]
    assert gate["record"] in effort["references"]
