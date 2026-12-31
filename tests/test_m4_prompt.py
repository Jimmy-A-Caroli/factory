"""Check the execution contract for issue 6 with local policy files only."""
from pathlib import Path

import yaml


def read(name):
    return yaml.safe_load(Path(f"workflow/{name}.yaml").read_text())


def test_m4_traceability_and_evidence():
    plan = read("m4-prompt")
    spec = next(m for m in read("milestones")["milestones"] if m["id"] == "M4")
    assert plan["milestone"] == spec["id"] and plan["issue"] == spec["issue"]
    assert plan["context"]["dependencies"] == spec["depends_on"]
    assert plan["context"]["effort_days"] == spec["effort_days"]
    assert plan["initial_authority"] == "read_only" and plan["status"] == "proposed"
    for gate, field in (("entry", "decision"), ("exit", "criterion")):
        expected = spec[gate + "_gate"]
        assert (plan[gate]["id"], plan[gate][field]) == (expected["id"], expected["decision"])
        assert plan[gate]["ask"]
    assert list(plan["work"]) == [step["id"] for step in spec["submilestones"]]
    assert list(plan["acceptance"].values()) == spec["exit_criteria"]
    assert plan["rollback"]["instruction"] == spec["recovery"]
    assert plan["assessment"]["rows"] == [*plan["work"], *plan["acceptance"]]
    assert plan["assessment"]["results"] == ["passed", "failed", "blocked"]
    assert set(read("m3-prompt")["assessment"]["fields"]) <= set(plan["assessment"]["fields"])
    assert {c for step in plan["work"].values() for c in step["covers"]} == set(plan["acceptance"])
    for step in plan["work"].values():
        assert step["test"].startswith("tests/test_m4_") and step["cases"] and step["proof"]
    for key in ("entry", "work", "acceptance", "assessment", "efficiency", "exit"):
        assert key in plan["prompt"]


def test_m4_reuses_factory_boundaries_and_board_contract():
    plan = read("m4-prompt")
    task, github, bootstrap = read("tasks"), read("github"), read("bootstrap")
    board = plan["board"]
    assert board["statuses"] == dict(zip(task["states"], github["project"]["status"], strict=True))
    assert board["types"] == dict(zip(task["types"], github["project"]["planned_fields"]["Type"], strict=True))
    assert board["auto_add_filter"] == github["project"]["auto_add_filter"]
    assert plan["identity"]["marker"] == bootstrap["github"]["marker"]
    assert plan["checkpoint"]["required"] == bootstrap["privacy"]["checkpoint"]
    assert plan["checkpoint"]["key"] == read("registry")["identity"]["execution"]
    gate = next(g for g in read("gates")["gates"] if g["id"] == "development")
    assert plan["approval"]["outcomes"] == gate["outcomes"]
    assert plan["approval"]["stage"] == gate["stage"]
    assert set(plan["approval"]["channels"]) == {"owner_chat", "owner_label_event"}
    assert plan["approval"]["unknown"] == "blocked"
    assert plan["approval"]["max_ready_per_issue"] == 1
    assert plan["handoff"]["requires_isolation_gate"] == "M5-B"
    assert plan["handoff"]["execute_product_code"] is False
    assert plan["entry"]["defaults"]["repositories"] == []
    assert plan["entry"]["defaults"]["enabled"] is False
    assert plan["pilots"]["offline"]["network_calls"] == 0
    assert plan["pilots"]["github-private"]["requires_live_evidence"] is True


def test_m4_recovery_has_an_independent_countable_oracle():
    plan = read("m4-prompt")
    sample = plan["recovery_sample"]
    events = sample["events"]
    assert len({e["id"] for e in events}) == len(events) == 8
    assert len({e["issue"] for e in events}) == 2
    assert events[0]["issue"] != events[1]["issue"] and events[0]["at"] == events[1]["at"]
    assert sample["page_size"] == 1 and sample["interrupt_after_page"] == 1
    assert sample["replay_ids"] and set(sample["replay_ids"]) <= {e["id"] for e in events}
    assert [e["id"] for e in events if e["ready"]] == ["E5", "E6", "E7"]
    assert sample["expected"] == {
        "unique_events": 8, "lost": 0, "duplicate_effects": 0, "tasks": 2,
        "ready_transitions": 1, "final_ready": 0, "new_issues": 0,
        "repeat_writes": 0, "product_executions": 0,
    }
    assert plan["checkpoint"]["partial_page_advance"] is False
    assert plan["board"]["uncertain_write"] == "read_before_retry"
    assert plan["rollback"]["replay"] == "read_only"


def test_m4_usage_preserves_gates_on_the_zero_model_path():
    budget = read("m4-prompt")["efficiency"]
    policy = read("usage")["proposal"]
    for key in ("efficiency", "controls", "guardrails", "record"):
        assert set(policy[key]) <= set(budget[key])
    assert budget["live_write_replay"] is False
    assert budget["max_model_calls"] == dict(empty_poll=0, duplicate=0, known_plan=0, ci_wait=0)
    assert budget["pairs_per_class"] >= 10
    assert set(budget["classes"]) == {"triage", "correction", "resumption"}
    assert budget["missing_data"] == "inconclusive"
    assert budget["saving_target_percent"] == 20 and budget["advisory"] is True


def test_m4_guardrails_and_recovery_evidence():
    plan = read("m4-prompt")
    decision = plan["context"]
    assert decision["previous_gate"]["id"] == "M3-B"
    assert decision["previous_gate"]["permits_monitoring"] is False
    assert plan["roles"]["limits"] == read("execution")["limits"]
    assert plan["board"]["create_issues"] is False
    assert plan["board"]["stage_choices"] == read("github")["project"]["planned_fields"]["Stage"]
    assert plan["entry"]["defaults"]["persistent_schedule"] is False
    assert plan["entry"]["defaults"]["remote_writes"] is False
    assert plan["approval"]["priority_only_is_consent"] is False
    assert plan["approval"]["receipt_required"] is True
    assert plan["entry"]["defaults"]["proposed_label"] != "gate:review"
    assert set(plan["exit"]["requires"]) >= {
        "seven_passing_rows", "offline_recovery", "scoped_live_readback", "reviewer_evidence",
    }
    assert len({step["test"] for step in plan["work"].values()}) == 4
    assert plan["efficiency"]["first_pass"]["model_authority"] == "none"
    source = next(row for row in read("milestones")["milestones"] if row["id"] == "M4")
    for target, step in plan["work"].items():
        item = next(row for row in source["submilestones"] if row["id"] == target)
        assert (step["title"], step["deliver"], step["proof"]) == (
            item["title"], item["task"], item["proof"]
        )
