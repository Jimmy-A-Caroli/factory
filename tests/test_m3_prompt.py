"""Validate the M3 plan without provisioning either pilot."""
from pathlib import Path

import yaml


def read(name):
    return yaml.safe_load(Path(f"workflow/{name}.yaml").read_text())


def test_m3_gate_and_requirement_traceability():
    plan = read("m3-prompt")
    spec = next(row for row in read("milestones")["milestones"] if row["id"] == "M3")
    assert plan["issue"] == spec["issue"]
    assert plan["milestone"] == spec["id"]
    assert plan["context"]["dependencies"] == spec["depends_on"]
    assert plan["context"]["effort_days"] == spec["effort_days"]
    assert plan["initial_authority"] == "read_only"
    assert plan["entry"]["id"] == spec["entry_gate"]["id"]
    assert plan["exit"]["id"] == spec["exit_gate"]["id"]
    assert list(plan["work"]) == [step["id"] for step in spec["submilestones"]]
    criteria = plan["acceptance"]
    assert list(criteria.values()) == spec["exit_criteria"]
    covered = set()
    for step in plan["work"].values():
        assert step["proof"] and step["cases"] and step["covers"]
        assert step["test"].startswith("tests/test_m3_")
        covered.update(step["covers"])
    assert covered == set(criteria)
    assert set(plan["assessment"]["rows"]) == set(plan["work"]) | set(criteria)


def test_pilots_preserve_product_boundaries_and_common_gates():
    plan = read("m3-prompt")
    bootstrap = read("bootstrap")
    assert set(plan["pilots"]) == {"local", "github-private"}
    assert plan["pilots"]["local"]["remote_calls"] == 0
    assert plan["pilots"]["github-private"]["requires_live_evidence"] is True
    assert plan["creation"]["outcomes"] == read("gates")["gates"][0]["outcomes"]
    assert plan["handoff"]["development_authorized"] is False
    assert plan["handoff"]["files"] == bootstrap["plan"]["files"]
    assert plan["handoff"]["statuses"] == read("github")["project"]["status"]
    assert plan["handoff"]["marker"] == bootstrap["github"]["marker"]
    assert plan["handoff"]["required_gates"] == [g["id"] for g in read("gates")["gates"]]
    assert plan["checkpoint"]["required"] == bootstrap["privacy"]["checkpoint"]
    assert plan["checkpoint"]["key"] == read("registry")["identity"]["execution"]


def test_replay_and_measurement_are_bounded():
    plan = read("m3-prompt")
    recovery = plan["reconciliation"]
    assert recovery["interrupted_after"] == 2 and recovery["planned_issues"] == 3
    assert recovery["expected_creations_on_resume"] == 1
    assert recovery["expected_writes_on_repeat"] == 0
    assert recovery["ambiguous"] == "blocked"
    assert recovery["include_closed"] is True
    assert recovery["uncertain_write"] == "read_before_retry"
    policy = read("usage")["proposal"]
    for field in ("efficiency", "guardrails", "record", "controls"):
        assert set(policy[field]) <= set(plan["efficiency"][field])
    assert plan["efficiency"]["live_write_replay"] is False
    for section in ("entry", "work", "acceptance", "assessment", "efficiency", "exit"):
        assert section in plan["prompt"]
