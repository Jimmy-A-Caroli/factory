"""Keep the M2 execution plan aligned with the public contracts."""
from pathlib import Path

import yaml


def read(name):
    return yaml.safe_load(Path(f"workflow/{name}.yaml").read_text())


def test_m2_covers_the_roadmap_and_gates():
    plan = read("m2-prompt")
    milestone = next(m for m in read("milestones")["milestones"] if m["id"] == "M2")
    assert plan["milestone"] == milestone["id"]
    assert plan["issue"] == milestone["issue"]
    assert plan["context"]["dependencies"] == milestone["depends_on"]
    assert plan["context"]["effort_days"] == milestone["effort_days"]
    assert plan["entry"]["id"] == milestone["entry_gate"]["id"]
    assert plan["exit"]["id"] == milestone["exit_gate"]["id"]
    assert plan["initial_authority"] == "read_only"
    assert list(plan["work"]) == [step["id"] for step in milestone["submilestones"]]
    criteria = plan["acceptance"]
    assert list(criteria.values()) == milestone["exit_criteria"]
    covered = set()
    for step in plan["work"].values():
        assert step["proof"] and step["cases"]
        assert step["test"].startswith("tests/test_m2_")
        covered.update(step["covers"])
    assert covered == set(criteria)


def test_resume_and_usage_preserve_existing_contracts():
    plan = read("m2-prompt")
    assert plan["checkpoint"]["required"] == read("bootstrap")["privacy"]["checkpoint"]
    policy = read("usage")["proposal"]
    for field in ("efficiency", "guardrails", "record", "controls"):
        assert set(policy[field]) <= set(plan["efficiency"][field])
    for key in ("entry", "work", "acceptance", "assessment", "efficiency", "exit"):
        assert key in plan["prompt"]
