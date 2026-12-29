"""Cross-check public M3 evidence without opening either private destination."""
from pathlib import Path
import re

import yaml


def read(path):
    return yaml.safe_load(Path(path).read_text())


def test_m3_board_evidence_and_exit_boundary():
    milestone = next(m for m in read("workflow/milestones.yaml")["milestones"] if m["id"] == "M3")
    task = next(t for t in read("workflow/tasks.yaml")["tasks"] if t["id"] == "m3")
    report = read(milestone["assessment"])
    plan = read(milestone["design"])
    assert report["issue"] == task["issue"] == milestone["issue"] == plan["issue"]
    assert report["entry"] == milestone["entry_gate"]["record"] in task["memory_refs"]
    assert report["entry"] == plan["entry"]["evidence"]
    assert read(report["entry"])["revision"] == report["base_sha"]
    rows = report["assessment"]
    assert [row["id"] for row in rows] == plan["assessment"]["rows"]
    for row in rows:
        assert all(row[field] for field in plan["assessment"]["fields"])
        assert row["base_sha"] == report["base_sha"]
        assert row["candidate_sha"] == report["candidate_sha"]
        assert row["result"] in plan["assessment"]["results"]

    check = report["board_recheck"]
    assert check["owner_filter"] == read("workflow/github.yaml")["project"]["auto_add_filter"]
    assert check["source"] == "direct_owner_statement"
    assert check["authenticated_workflow_matches"] == 1 and check["enabled"] is True
    assert check["only_workflow_changed"] and check["stable_inventory"]
    assert check["authenticated_reads"] > 0 and check["writes"] == 0
    assert re.fullmatch(r"[a-f0-9]{40}", check["verifier_sha"])

    gate = milestone["exit_gate"]
    assert gate["id"] == plan["exit"]["id"] == "M3-B"
    if report["acceptance"] == "approved":
        decision = read(gate["record"])
        assert decision["id"] == gate["id"] and decision["decision"] == gate["result"] == "approved"
        assert decision["actor"] == read(report["entry"])["actor"]
        assert decision["revision"] == report["integrated_sha"]
        assert gate["record"] in task["memory_refs"]
    else:
        assert "record" not in gate and task["state"] != "done" and milestone["status"] != "Done"
    if milestone.get("next_gate") == gate["id"] or report["acceptance"] == "approved":
        assert all(row["result"] == "passed" for row in rows)
