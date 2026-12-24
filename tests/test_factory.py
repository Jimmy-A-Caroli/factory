"""Contratti comuni della factory, verificati senza servizi esterni."""
from pathlib import Path
import subprocess

import pytest
import yaml


def read(path):
    return yaml.safe_load(Path(path).read_text(encoding="utf-8"))


def test_validator():
    subprocess.run(["ruby", "scripts/validate.rb"], check=True)


def test_baseline_is_mandatory():
    stages = read("factory.yaml")["blueprint"]["stages"]
    assert stages["implement"]["to"] == "baseline"
    assert stages["baseline"]["worker"] == "reviewer"
    assert {edge["stage"] for edge in stages["baseline"]["to"]} == {
        "verify", "implement", "handoff"
    }
    incoming = {
        name for name, stage in stages.items()
        if "verify" in [e["stage"] if isinstance(e, dict) else e
                        for e in (stage["to"] if isinstance(stage["to"], list) else [stage["to"]])]
    }
    assert incoming == {"baseline"}
    gates = {g["id"]: g["stage"] for g in read("workflow/gates.yaml")["gates"]}
    assert gates.items() >= {
        "creation": "discovery", "development": "design", "visual": "preview",
        "planning": "plan_review", "baseline": "baseline", "verification": "verify",
    }.items()


def test_baseline_runner_and_ci():
    policy = read("workflow/baseline.yaml")
    assert policy["stage"] == policy["gate"] == "baseline"
    assert {"bug", "feature", "hotfix"} <= set(policy["changes"])
    runner = policy["suite"]["runner"]
    assert Path(runner).is_file()
    ci = read(".github/workflows/baseline.yml")
    assert "pull_request" in ci["on"]
    assert "main" in ci["on"]["push"]["branches"]
    assert ci["permissions"] == {"contents": "read"}
    job = ci["jobs"]["baseline"]
    assert "pull_request.base.sha" in job["env"]["BASE_SHA"]
    assert "event.before" in job["env"]["BASE_SHA"]
    assert runner in job["steps"][-1]["run"]


def test_roadmap_and_tasks():
    plan = read("workflow/milestones.yaml")
    milestones = {row["id"]: row for row in plan["milestones"]}
    assert len(milestones) == len(plan["milestones"])
    for key, row in milestones.items():
        assert row["exit_criteria"]
        assert row["issue"].startswith(f"https://github.com/{plan['repository']}/issues/")
        assert set(row["depends_on"]) <= milestones.keys() - {key}
    for task in read("workflow/tasks.yaml")["tasks"]:
        assert task["milestone"] in milestones
        assert task["acceptance"]
        assert all(Path(ref).is_file() for ref in task["memory_refs"])


def test_product_bootstrap_preserves_existing_plan(tmp_path):
    product = tmp_path / "product"
    subprocess.run(["git", "init", "-q", str(product)], check=True)
    command = ["ruby", "scripts/project.rb", "init", str(product)]
    subprocess.run(command, check=True)
    plan = product / ".factory"
    assert {p.name for p in plan.iterdir()} == set(read("workflow/bootstrap.yaml")["plan"]["files"])
    brief = plan / "brief.yaml"
    brief.write_text("problem: prova\n")
    subprocess.run(command, check=True)
    assert brief.read_text() == "problem: prova\n"
    result = subprocess.run(["ruby", "scripts/project.rb", "check", str(product)])
    assert result.returncode != 0  # Piano incompleto.


@pytest.mark.parametrize("task", ["../escape", "/absolute", "a b"])
def test_conda_rejects_invalid_task_ids(task):
    result = subprocess.run(["bash", "scripts/task-env.sh", task, "create"])
    assert result.returncode == 2
