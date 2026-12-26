"""Link owner acceptance to the verified offline scope and its exact revisions."""
from pathlib import Path
import re

import yaml


def read(path):
    return yaml.safe_load(Path(path).read_text())


def test_m2_handoff():
    roadmap = read("workflow/milestones.yaml")["milestones"]
    m2 = next(item for item in roadmap if item["id"] == "M2")
    task = next(item for item in read("workflow/tasks.yaml")["tasks"] if item["id"] == "m2")
    assert m2["status"] == "Done" and "next_gate" not in m2
    assert (task["state"], task["stage"]) == ("done", "handoff")
    report = read(m2["assessment"])
    decision = read(m2["exit_gate"]["record"])
    assert report["acceptance_record"] == m2["exit_gate"]["record"] in task["memory_refs"]
    assert report["acceptance"] == m2["exit_gate"]["result"] == decision["decision"] == "approved"
    assert decision["id"] == report["gate"] == m2["exit_gate"]["id"] == "M2-B"
    assert decision["actor"] == read(report["entry"])["actor"]
    assert task["issue"] == m2["issue"] == report["issue"] in decision["evidence"]
    assert {row["id"] for row in report["assessment"] if row["result"] == "passed"} == {
        "M2.1", "M2.2", "M2.3", "M2.4", "C1", "C2", "C3"}
    assert report["integrated_sha"] == decision["revision"] == "a5967cad496a57231733ed5b01b2c5bf5436ad50"
    assert report["candidate_sha"] == "958e3e9b747c613f92d86034284b664d11c55f6f"
    assert report["tests_passed"] == decision["tests_passed"] == 228
    assert report["verification"] in decision["evidence"]
    assert re.fullmatch(r"https://github.com/.+/actions/runs/[0-9]+", report["verification"])
    assert read("memory/effort/m2.yaml")["pilot"]["observed_savings_percent"] is None
