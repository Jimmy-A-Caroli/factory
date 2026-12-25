"""Cross-check release evidence and forecast against the approved M1 contract."""
from pathlib import Path

import pytest
import yaml


def read(path):
    return yaml.safe_load(Path(path).read_text())


def test_acceptance_links():
    plan = next(m for m in read("workflow/milestones.yaml")["milestones"] if m["id"] == "M1")
    task = next(t for t in read("workflow/tasks.yaml")["tasks"] if t["id"] == "m1")
    assert plan["status"] == "Done" and "next_gate" not in plan
    assert (task["state"], task["stage"]) == ("done", "handoff")
    report = read(plan["assessment"])
    assert report["acceptance"] in task["memory_refs"]
    decision = read(report["acceptance"])
    assert decision["id"] == plan["exit_gate"]["id"] == "M1-B"
    assert decision["decision"] == report["decision"] == "approved"
    assert decision["revision"] == report["integrated_sha"] == "8b21f3b345a017e1d85f3479c6a437ba7ec3eb1b"
    assert plan["issue"] == task["issue"] == report["issue"] in decision["evidence"]
    assert report["suite_result"]["passed"] == decision["tests_passed"] == 174
    assert {r["id"] for r in report["assessment"] if r["outcome"] == "passed"} == {
        "M1.1", "M1.2", "M1.3", "M1.4", "C1", "C2", "C3"}
    assert {r["id"] for r in report["guided"]["cases"] if r["outcome"] == "passed"} == {
        "T1", "T2", "T3", "T4", "T5"}


@pytest.mark.parametrize("bound", [0, 1])
def test_monthly_mix(bound):
    data = read("memory/effort/m1.yaml")["usage_estimate"]
    model = data["forecast"]
    assert sum(model["mix"].values()) == 100
    total = 0
    for name, count in model["mix"].items():
        example = data["examples"][name]
        cost = sum(example.get(role, 0) * (rates["input"][bound] + rates["output"][bound])
                   for role, rates in data["assumptions_per_call"].items())
        assert cost == example["total"][bound]
        total += cost * count
    for users, pair in model["monthly_tokens"].items():
        assert pair[bound] == users * total


def test_presentation():
    decision = read("memory/decisions/0005-m1-b.yaml")
    assert decision["visual"]["decision"] == "approved"
    assert Path(decision["visual"]["deck"]).read_bytes().startswith(b"%PDF-")
    for image in decision["visual"]["pages"]:
        data = Path(image).read_bytes()
        assert data[:8] == b"\x89PNG\r\n\x1a\n"
        assert (int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")) == (1600, 900)
