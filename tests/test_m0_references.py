"""One mutation per checkout. A nonzero exit alone is insufficient."""
import subprocess

import pytest

from conftest import change, rejected

TASKS = "workflow/tasks.yaml"
PLAN = "workflow/milestones.yaml"
GATES = "workflow/gates.yaml"
GRAPH = "factory.yaml"
CATALOG = "templates/catalog.yaml"


def by_id(data, field, key):
    return next(row for row in data[field] if row["id"] == key)


@pytest.mark.parametrize("file,ref,mutate", [
    (TASKS, "M999", lambda d: by_id(d, "tasks", "m0-baseline").update(milestone="M999")),
    (TASKS, "m0-baseline", lambda d: by_id(d, "tasks", "bootstrap").update(id="m0-baseline")),
    (TASKS, "id", lambda d: by_id(d, "tasks", "m0-baseline").update(id=" ")),
    (TASKS, "m0-baseline", lambda d: by_id(d, "tasks", "m0-baseline").update(acceptance=[])),
    (TASKS, "fake", lambda d: by_id(d, "tasks", "m0-baseline").update(state="fake")),
    (TASKS, "other", lambda d: by_id(d, "tasks", "m0-baseline").update(type="other")),
    (TASKS, "lost", lambda d: by_id(d, "tasks", "m0-baseline").update(stage="lost")),
    (TASKS, "missing.yaml", lambda d: by_id(d, "tasks", "m0-baseline").update(memory_refs=["memory/missing.yaml"])),
    (TASKS, "factory.yaml", lambda d: by_id(d, "tasks", "m0-baseline").update(memory_refs=["memory/../factory.yaml"])),
    (GATES, "creation", lambda d: by_id(d, "gates", "development").update(id="creation")),
    (GATES, "baseline", lambda d: by_id(d, "gates", "baseline").update(stage="verify")),
    (PLAN, "M1", lambda d: by_id(d, "milestones", "M1").update(depends_on=["M3"])),
    (PLAN, "M999", lambda d: by_id(d, "milestones", "M1").update(depends_on=["M999"])),
    (PLAN, "M0", lambda d: by_id(d, "milestones", "M0").update(exit_criteria=[" "])),
    (PLAN, "M9.8", lambda d: by_id(d, "milestones", "M0")["submilestones"][0].update(id="M9.8")),
    (PLAN, "M1", lambda d: by_id(d, "milestones", "M1").update(issue=by_id(d, "milestones", "M0")["issue"])),
    (PLAN, "M0", lambda d: by_id(d, "milestones", "M0").update(issue="https://github.com/x/y/issues/2")),
    (CATALOG, "invalid", lambda d: d["profiles"][0]["modules"].append("invalid")),
    (GRAPH, "unknown", lambda d: d["blueprint"]["stages"]["design"].update(worker="unknown")),
    (GRAPH, "nowhere", lambda d: d["blueprint"]["stages"]["plan"].update(to="nowhere")),
    (GRAPH, "orphan", lambda d: d["blueprint"]["stages"].update(
        orphan=dict(worker="foreman", prompt="sample", to="end"))),
    (GRAPH, "handoff", lambda d: d["blueprint"]["stages"]["handoff"].update(to="handoff")),
    (GRAPH, "implement", lambda d: d["blueprint"]["stages"]["implement"].update(to="verify")),
    (GRAPH, "verify", lambda d: d["blueprint"]["stages"]["triage"]["to"].append(
        dict(stage="verify", when="bypass"))),
    (GRAPH, "plan", lambda d: d["blueprint"]["stages"]["intake"]["to"].append(
        dict(stage="plan", when="bypass creation"))),
])
def test_invalid_reference(checkout, file, ref, mutate):
    change(checkout, file, mutate)
    rejected(checkout, file, ref)


def test_duplicate_yaml_key(checkout):
    with (checkout / PLAN).open("a") as out:
        out.write("version: 9\n")
    rejected(checkout, PLAN, "version")


def test_memory_symlink_outside(checkout):
    (checkout / "memory/link.yaml").symlink_to(checkout / GRAPH)
    change(checkout, TASKS, lambda d: by_id(d, "tasks", "m0-baseline").update(memory_refs=["memory/link.yaml"]))
    rejected(checkout, TASKS, "link.yaml")


def test_review_loop_with_exit(checkout):
    # The shipped design, preview, baseline and verification stages all allow revision.
    subprocess.run(["ruby", "scripts/validate.rb"], cwd=checkout, check=True)
